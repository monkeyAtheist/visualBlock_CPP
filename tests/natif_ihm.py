"""Plusieurs fenêtres dans une IHM, sur un vrai Windows : celles d'Edge, que le programme ouvre lui-même, et celles de bureau.

    python -X utf8 tests/natif_ihm.py preparer [--dossier <essais>]
    python -X utf8 tests/natif_ihm.py jouer [--dossier <essais>] [--calme <secondes>] [--patience <secondes>] [vue] [face] [agrandie] [exemple] [bureau]

« preparer » compile les programmes, et les lance une fois sans ouvrir de fenêtre : un antivirus retient volontiers, une minute parfois,
un exécutable qu'il n'a jamais vu. « jouer » attend que personne ne se serve du poste, comme
tests/natif_fenetre.py, dont il prend les gestes ; si quelqu'un revient au clavier ou à la souris, il ferme tout et s'arrête. Il ne lit,
ne nomme, ne clique et ne ferme que les fenêtres de ses programmes. Ses images : une fenêtre à la fois, jamais l'écran. Il faut
l'outil compilé par build.bat (ou FILAIRE), g++ dans le PATH.

Ce que Playwright cache — il dit à chaque page qu'elle a le clavier, et ses clics n'en donnent à aucune fenêtre — se voit ici : les
pages ne sont que lues, par le port de débogage ; les clics et les touches sont de vrais clics et de vraies touches.
"""
import base64
import http.client
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import time
import traceback
import types
import urllib.parse

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, ICI)
# Les programmes viennent de suites qui importent, pour d'autres essais, des modules que Python n'a pas sous Windows.
if os.name == "nt":
    for absent in ("pty", "termios", "tty"):
        sys.modules.setdefault(absent, types.ModuleType(absent))

LARGE, HAUT = 560, 360                                                  # la zone du banc (ZONE, tests/test_fenetres_ihm.py)
PROGRAMMES = {"vue": ("Vue", {}), "face": ("Face", {}), "agrandie": ("VueAgrandie", {"start": "maximized"}), "bureau": ("Bureau", {"kind": "desktop"})}


def port_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Prise:
    """Une page du navigateur, lue par son port de débogage, qui n'en apprend rien : ni clavier, ni clic."""

    def __init__(self, adresse):
        u = urllib.parse.urlsplit(adresse)
        self.s = socket.create_connection((u.hostname, u.port), timeout=15)
        cle = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET {u.path} HTTP/1.1\r\nHost: {u.netloc}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {cle}\r\n"
                        "Sec-WebSocket-Version: 13\r\n\r\n").encode())
        self.f, self.n = self.s.makefile("rb"), 0
        assert b" 101 " in self.f.readline()
        while self.f.readline().strip():
            pass

    def ecrit(self, corps, sorte=1):
        masque, n = os.urandom(4), len(corps)
        taille = bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack(">H", n)
        self.s.sendall(bytes([0x80 | sorte]) + taille + masque + bytes(c ^ masque[k % 4] for k, c in enumerate(corps)))

    def recoit(self):
        tout = b""
        while True:
            tete = self.f.read(2)
            if len(tete) < 2:
                raise ConnectionError("la page est partie")
            n = tete[1] & 127
            n = struct.unpack(">H", self.f.read(2))[0] if n == 126 else struct.unpack(">Q", self.f.read(8))[0] if n == 127 else n
            corps, sorte = self.f.read(n), tete[0] & 15
            if sorte == 9:
                self.ecrit(corps, 10)
            elif sorte == 8:
                raise ConnectionError("la page est partie")
            else:
                tout += corps
                if tete[0] & 128:
                    return tout.decode("utf-8")

    def lis(self, js):
        self.n += 1
        self.ecrit(json.dumps({"id": self.n, "method": "Runtime.evaluate", "params": {"expression": js, "returnByValue": True, "awaitPromise": True, "userGesture": False}}).encode())
        while True:
            m = json.loads(self.recoit())
            if m.get("id") == self.n:
                assert "error" not in m and "exceptionDetails" not in m["result"], m
                return m["result"]["result"].get("value")

    evaluate = lis                                                      # ce que les gestes demandent à une page de Playwright


# Où est une page, sa taille, ce qui l'entoure, son écran.
OU = """({ x: screenX, y: screenY, w: innerWidth, h: innerHeight, bord: [outerWidth - innerWidth, outerHeight - innerHeight], densite: devicePixelRatio,
  ecran: [screen.availLeft, screen.availTop, screen.availWidth, screen.availHeight], clavier: document.hasFocus(), cachee: document.hidden, titre: document.title,
  barre: matchMedia('(display-mode: browser)').matches })"""


class Essai:
    """Un programme lancé pour de bon, le navigateur qu'il ouvre, et de quoi les lire."""

    def __init__(self, poste, exe, dossier, dit):
        from test_ihm_transport import Ihm
        self.poste, self.dossier, self.dit, self.rates, self.photos = poste, dossier, dit, [], 0
        self.cdp, self.prises = port_libre(), {}
        poste.marque()
        self.debut = time.time()
        self.arrivee = 150                                              # la première page, au plus : l'antivirus
        self.i = Ihm(exe, bonjour=False, adresse=False, env={**poste.env, "FILAIRE_IHM_PROFILE": os.path.join(dossier, "profil"),
                                                             "FILAIRE_IHM_FLAGS": " ".join([*poste.options, f"--remote-debugging-port={self.cdp}"])})

    def verifie(self, quoi, vrai, **plus):
        self.dit("bon " if vrai else "RATÉ", quoi, json.dumps(plus, ensure_ascii=False) if plus else "")
        if not vrai:
            self.rates.append(quoi)
        return vrai

    def attend(self, condition, delai=8.0, pas=0.03):
        """Ce que rend la condition, dès qu'elle est vraie ; None si elle ne l'est pas à temps."""
        limite = time.time() + delai
        while True:
            self.poste.surveille()
            vu = condition()
            if vu:
                return vu
            if time.time() > limite:
                return None
            time.sleep(pas)

    def dors(self, duree):
        self.attend(lambda: False, duree)

    # --- les pages ---

    def pages(self):
        """{ nom de la fenêtre ('' : celle du programme) : (adresse, prise) }."""
        c = http.client.HTTPConnection("127.0.0.1", self.cdp, timeout=5)
        try:
            c.request("GET", "/json/list")
            toutes = json.loads(c.getresponse().read())
        except (OSError, ValueError, http.client.HTTPException):
            return {}
        finally:
            c.close()
        siennes = [p for p in toutes if p["type"] == "page" and re.match(r"http://127\.0\.0\.1:\d+/\?", p["url"])]
        return {(re.search(r"[?&]w=(\w+)", p["url"]) or [None, ""])[1]: (p["url"], p["webSocketDebuggerUrl"]) for p in siennes}

    def page(self, nom="", delai=0):
        """La page d'une fenêtre, dessinée."""
        dessinee = "document.querySelector('" + (".decor-popup.fw-whole" if nom else ".face-item") + "') !== null"

        def la():
            url, adresse = self.pages().get(nom, ("", ""))
            if not adresse:
                return None
            if self.prises.get(nom, ("",))[0] != adresse:
                self.prises[nom] = (adresse, Prise(adresse))
            try:
                return self.prises[nom][1] if self.prises[nom][1].lis(dessinee) else None
            except (OSError, AssertionError, KeyError):
                self.prises.pop(nom, None)
                return None
        prise = self.attend(la, delai or self.arrivee)
        self.arrivee = 25
        assert prise, ("pas de page", nom, self.pages(), self.i.p.poll(), self.i.erreurs[-5:])
        if not self.i.port:
            self.i.adresse(self.pages()[""][0])
        return prise

    def stable(self, prise, delai=4.0):
        """Où est la page, une fois qu'elle ne bouge plus."""
        avant = [None, 0.0]

        def posee():
            ici = prise.lis(OU)
            sans = {k: v for k, v in ici.items() if k != "clavier"}
            if sans != avant[0]:
                avant[:] = [sans, time.time()]
            return ici if time.time() - avant[1] > 0.4 else None
        return self.attend(posee, delai) or prise.lis(OU)

    # --- le programme ---

    def valeurs(self):
        self.i.etat(since=0, page="")
        return self.i.valeurs

    def ordonne(self, commande, valeur=True):
        """Une commande du banc : le diagramme fait ce qu'elle demande (ORDRES, tests/test_fenetres_ihm.py)."""
        faits = self.valeurs().get("faits", 0)
        assert self.i.regle(commande, valeur)[0] == 200
        assert self.attend(lambda: self.valeurs().get("faits", 0) > faits), commande

    def notes(self, sorte):
        return [x.split("|")[1] for x in self.valeurs().get("texte", "").splitlines() if x.split("|")[0] == sorte]

    # --- le système ---

    def fenetre(self, titre, delai=5):
        f = self.attend(lambda: next((f for f in self.poste.siennes() if f["titre"] == titre or f["titre"].startswith(titre + " - ")), None), delai)
        assert f, ("pas de fenêtre", titre, self.poste.siennes())
        return f

    def devant(self, titre, quoi, delai=2.0):
        """Cette fenêtre passe devant les autres, et prend le clavier."""
        t = time.time()
        vu = self.attend(lambda: (self.poste.devant() or "").split(" - ")[0] == titre, delai)
        return self.verifie(quoi, bool(vu), ms=round((time.time() - t) * 1000), devant=self.poste.devant(), ordre=self.poste.ordre())

    def photo(self, titre, nom):
        self.photos += 1
        self.poste.photo(self.fenetre(titre)["h"], os.path.join(self.dossier, f"{self.photos:02d}-{nom}.png"))

    def fini(self, quoi, attendu=0):
        code = self.attend(lambda: self.i.p.poll() is not None and [self.i.p.returncode], 15)
        self.verifie(quoi, code == [attendu], code=code)
        reste = self.attend(lambda: not self.poste.siennes(), 6)
        self.verifie("il ne reste aucune fenêtre", bool(reste), restent=[f["titre"] for f in self.poste.siennes()])

    def range(self):
        if self.i.p.poll() is None:
            self.i.p.kill()
        self.poste.ferme_tout()


def a_sa_taille(p, large, haut):
    """Cette page a-t-elle cette taille ? Sur un écran à 125 ou 150 %, un ou deux pixels de plus : jamais de moins, il lui faudrait défiler."""
    trop = 0 if p["densite"] == int(p["densite"]) else 2
    return 0 <= p["w"] - large <= trop and 0 <= p["h"] - haut <= trop


def joue_banc(e, vue):
    """Le banc : « Journal », ouverte au départ, est une vraie fenêtre ; « Outils » aussi, que le diagramme ouvre."""
    principale, journal = e.page(), e.page("Journal")
    e.dit("les deux pages sont dessinées en", round(time.time() - e.debut, 1), "s")
    e.dors(1.0)
    p, j = e.stable(principale), e.stable(journal)
    fp, fj = e.fenetre("Banc des fenêtres"), e.fenetre("Journal")
    e.verifie("deux fenêtres, chacune son titre", len(e.poste.siennes()) == 2, titres=[f["titre"] for f in e.poste.siennes()])
    e.verifie("la fenêtre du programme a sa taille", a_sa_taille(p, LARGE, HAUT), page=p, systeme=fp)
    e.verifie("« Journal », ouverte sans qu'on clique, a la sienne", a_sa_taille(j, 360, 200), page=j, systeme=fj)
    e.verifie("ni l'une ni l'autre n'a de barre d'adresse", all(q["bord"][1] < 60 and not q["barre"] for q in (p, j)), programme=p["bord"], journal=j["bord"])   # la barre de titre, seule
    milieu = j["ecran"][0] + j["ecran"][2] / 2, j["ecran"][1] + j["ecran"][3] / 2
    la = j["x"] + (j["w"] + j["bord"][0]) / 2, j["y"] + (j["h"] + j["bord"][1]) / 2
    e.verifie("sans place, elle est au centre de l'écran", abs(milieu[0] - la[0]) <= 3 and abs(milieu[1] - la[1]) <= 3, milieu=milieu, elle=la)
    e.verifie("ses pixels sont ceux de l'écran", all(abs(a - b * j["densite"]) <= 2 for a, b in zip(fj["page"], (j["w"], j["h"]))), systeme=fj["page"], densite=j["densite"])
    e.devant("Journal", "ouverte au départ, elle est devant")
    e.photo("Banc des fenêtres", "programme")
    e.photo("Journal", "journal")
    e.ordonne("equipe")
    outils = e.page("Outils")
    o = e.stable(outils)
    e.verifie("« Outils », que le diagramme ouvre, est à la place et à la taille de ses réglages", (o["x"], o["y"]) == (700, 80) and a_sa_taille(o, 320, 220), page=o)
    e.devant("Outils", "elle s'ouvre devant")
    e.ordonne("grossit")
    e.verifie("« Loupe », qui dépend d'elle, s'affiche dans elle", e.attend(lambda: outils.lis("[...document.querySelectorAll('.decor-popup:not(.fw-whole)')].filter((b) => !b.hidden).length") == 1))
    e.photo("Outils", "outils")
    # Au premier plan : après un clic dans la principale ; puis sans que personne n'ait cliqué.
    e.poste.clic(fp["h"], principale, 300, 340)
    e.devant("Banc des fenêtres", "un clic dans la fenêtre du programme la met devant")
    e.ordonne("devant")
    e.devant("Journal", "« Mettre au premier plan », juste après un clic")
    e.poste.active(fp["h"])
    e.devant("Banc des fenêtres", "la fenêtre du programme, remise devant")
    e.dors(6)
    e.ordonne("devant", False)
    e.devant("Journal", "« Mettre au premier plan », sans clic : le programme s'en charge")
    # L'utilisateur la ferme : au clavier, puis par sa croix.
    e.poste.touches(e.fenetre("Outils")["h"], "Alt+F4")
    e.verifie("Alt+F4 ferme « Outils », et le diagramme l'apprend", bool(e.attend(lambda: e.notes("fenêtre fermée") == ["Outils"])), notes=e.notes("fenêtre fermée"))
    e.verifie("celle qui en dépend se ferme avec elle", bool(e.attend(lambda: not e.valeurs().get("#Loupe.shown"))))
    e.ordonne("equipe", False)
    e.page("Outils")
    e.poste.ferme(e.fenetre("Outils")["h"])
    e.verifie("sa croix aussi", bool(e.attend(lambda: e.notes("fenêtre fermée") == ["Outils", "Outils"])), notes=e.notes("fenêtre fermée"))
    # On la laisse ailleurs : le diagramme la ferme et la rouvre, elle y revient ; trois fois, sans grandir. À 150 %, une place et une
    # taille impaires n'ont pas de pixel de page à elles : c'est là qu'un navigateur arrondit. Puis sur l'autre écran.
    lieux = [("ailleurs sur le même écran", (451, 601, 701, 521))] + [(f"sur l'écran {k}", lieu) for k, lieu in enumerate(e.poste.ailleurs(), 2)]
    ouverte = True
    for quoi, lieu in lieux:
        e.poste.pose(e.fenetre("Journal")["h"], *lieu)
        avant = e.stable(e.page("Journal"))
        cadres = [e.fenetre("Journal")["cadre"]]
        for _ in range(3):
            e.ordonne("referme", ouverte)
            e.verifie(f"{quoi} : le diagramme la ferme", bool(e.attend(lambda: "Journal" not in e.pages())))
            e.ordonne("journalise", ouverte)
            ouverte = not ouverte
            apres = e.stable(e.page("Journal"))
            cadres.append(e.fenetre("Journal")["cadre"])
        proche = all(abs(apres[k] - avant[k]) <= 1 for k in "xy") and a_sa_taille(apres, avant["w"], avant["h"]) and apres["densite"] == avant["densite"]
        e.verifie(f"{quoi} : elle s'y rouvre, à sa taille", proche, avant=avant, apres=apres)
        e.verifie(f"{quoi} : rouverte trois fois, elle ne grandit pas", cadres[1] == cadres[2] == cadres[3], cadres=cadres)
        e.devant("Journal", f"{quoi} : elle s'y rouvre devant")
        e.photo("Journal", "rouverte")
    # La fenêtre du programme, réduite, tient toujours les autres.
    journal = e.page("Journal")
    e.poste.reduit(fp["h"])
    e.dors(1.5)
    if vue:
        lu = "document.querySelector('[data-key=\"Double\"] input').value"
        t = time.time()
        assert e.i.regle("niveau", 42)[0] == 200
        vu = e.attend(lambda: journal.lis(lu) == "42", 5, 0.01)
        e.verifie("celle du programme réduite, « Journal » suit toujours", bool(vu), ms=round((time.time() - t) * 1000), valeur=journal.lis(lu), cachee=principale.lis("document.hidden"))
        # Une modale de la principale, ouverte de « Journal » : la principale revient, devant.
        x, y = journal.lis("(() => { const r = document.querySelector('[data-key=\"Interroge\"] button').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()")
        e.poste.clic(e.fenetre("Journal")["h"], journal, x, y)
        e.devant("Banc des fenêtres", "« Question » s'ouvre dans la fenêtre du programme, qui revient devant")
        e.verifie("elle n'est plus réduite", not e.fenetre("Banc des fenêtres")["reduite"])
        e.photo("Banc des fenêtres", "modale")
        e.ordonne("repond")
    else:
        e.poste.rouvre(fp["h"])
    e.verifie("la fenêtre du programme est rouverte", bool(e.attend(lambda: not e.fenetre("Banc des fenêtres")["reduite"])))
    # Rechargée, elle rouvre les autres.
    principale.lis("setTimeout(() => location.reload(), 50) && 0")
    e.dors(0.6)
    e.prises.clear()
    e.page()
    e.verifie("rechargée, elle rouvre « Journal »", e.stable(e.page("Journal"))["w"] >= 80 and "Journal" in e.pages(), pages=sorted(e.pages()))
    e.i.regle("ferme", True)
    e.fini("le diagramme ferme la fenêtre du programme : les autres se ferment, le programme finit")


def joue_agrandie(e, _):
    """Agrandie, la fenêtre du programme l'est seule."""
    e.page()
    j = e.stable(e.page("Journal"))
    e.verifie("la fenêtre du programme est agrandie", bool(e.attend(lambda: e.fenetre("Banc des fenêtres")["agrandie"])), systeme=e.fenetre("Banc des fenêtres"))
    e.verifie("« Journal » garde sa taille", a_sa_taille(j, 360, 200) and not e.fenetre("Journal")["agrandie"], page=j)
    e.photo("Banc des fenêtres", "agrandie")
    e.poste.ferme(e.fenetre("Banc des fenêtres")["h"])
    e.fini("sa croix ferme tout, et le programme finit")


def joue_exemple(e, _):
    """DemoVueFenetres, comme on s'en sert : à la souris."""
    page = e.page()
    e.stable(page)

    def clique(prise, titre, selecteur):
        x, y = prise.lis(f"(() => {{ const r = document.querySelector({json.dumps(selecteur)}).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }})()")
        e.poste.clic(e.fenetre(titre)["h"], prise, x, y)

    e.photo("Étuve", "etuve")
    clique(page, "Étuve", "#ouvre button")
    e.verifie("« Réglages » s'ouvre dans la fenêtre du programme", bool(e.attend(lambda: page.lis("(() => { const b = document.querySelector('#reglages'); return !!b && !b.hidden && b.isConnected; })()"))))
    e.photo("Étuve", "reglages")
    clique(page, "Étuve", "#consulte button")
    t = time.time()
    journal = e.page("journal")
    j = e.stable(journal)
    e.verifie("« Journal » s'ouvre à part", a_sa_taille(j, 340, 220) and (j["x"], j["y"]) == (700, 80), page=j, s=round(time.time() - t, 1))
    e.devant("Journal", "un clic l'ouvre devant")
    e.photo("Journal", "journal")
    e.poste.ferme(e.fenetre("Journal")["h"])
    e.verifie("sa croix la ferme", bool(e.attend(lambda: "journal" not in e.pages())))
    clique(page, "Étuve", '#menus button[data-menu="fenetres"]')
    e.verifie("le menu se déroule", bool(e.attend(lambda: page.lis("!!document.querySelector('#menus [data-article=\"lire\"]')"))))
    e.photo("Étuve", "menu")
    clique(page, "Étuve", '#menus [data-article="lire"]')
    e.page("journal")
    e.devant("Journal", "l'article du menu la rouvre devant")
    clique(page, "Étuve", "#finit button")
    e.verifie("« Quitter » retient les autres", bool(e.attend(lambda: page.lis("document.querySelectorAll('.fw-veil').length > 0"))))
    e.photo("Étuve", "quitter")
    clique(page, "Étuve", "#oui button")
    e.fini("« Oui » finit le programme, et ferme « Journal »")


# --- les fenêtres de bureau -------------------------------------------------------------------------------------------------------

def joue_bureau(poste, exe, dossier, dit):
    """Le banc dans des fenêtres de bureau : le scénario attend de vrais gestes, et dit ce que voit la fenêtre."""
    from test_vue_web import vue_json
    rates = []

    def verifie(quoi, vrai, **plus):
        dit("bon " if vrai else "RATÉ", quoi, json.dumps(plus, ensure_ascii=False) if plus else "")
        if not vrai:
            rates.append(quoi)

    vue = vue_json(os.path.dirname(os.path.dirname(os.path.dirname(exe))))
    vue["items"] += [{"id": "c_" + c, "kind": "switch", "var": c, "x": 20 + 100 * k, "y": 170} for k, c in enumerate(["journalise", "devant", "equipe"])]
    etapes = ["voir:#ouvertes=Journal", "attendre:700", "etat:e0.json", "voir:e_mode=vrai", "attendre:200", "etat:e1.json", "attendre:3000", "etat:e2.json",
              "voir:#ouvertes=", "attendre:300", "etat:e3.json", "voir:#ouvertes=Journal", "attendre:600", "etat:e4.json", "voir:#ouvertes=Journal,Outils", "attendre:500", "etat:e5.json",
              "voir:c_devant=vrai", "attendre:500", "etat:e6.json", "voir:#ouvertes=Journal,Outils,Question", "attendre:400", "etat:e7.json", "voir:#ouvertes=jamais"]
    with open(os.path.join(dossier, "vue.json"), "w", encoding="utf-8") as f:
        json.dump(vue, f, ensure_ascii=False)
    with open(os.path.join(dossier, "scenario.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(etapes) + "\n")
    poste.marque()
    with open(os.path.join(dossier, "erreurs.txt"), "wb") as sorties:
        p = subprocess.Popen([exe], cwd=dossier, stdin=subprocess.DEVNULL, stdout=sorties, stderr=sorties, env={**os.environ, "FILAIRE_BUREAU_SCRIPT": "@scenario.txt", "FILAIRE_BUREAU_VUE": "vue.json"})

    def releve(nom, delai=30):
        chemin, limite = os.path.join(dossier, nom + ".json"), time.time() + delai
        while not os.path.exists(chemin):
            poste.surveille()
            assert time.time() < limite and p.poll() is None, (f"le scénario n'a pas écrit « {nom} »", p.poll())
            time.sleep(0.03)
        time.sleep(0.05)
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)

    def zone(e, fenetre, nom):
        dans = e["apart"][fenetre] if fenetre else e
        x0, y0, x1, y1 = dans["zones"][nom]
        return dans["window"]["x"] + (x0 + x1) / 2, dans["window"]["y"] + (y0 + y1) / 2

    def ou(e):
        return tuple(e["apart"]["Journal"]["window"][k] for k in "xywh")

    def h(titre):
        return next(f for f in poste.siennes("SDL_app") if f["titre"] == titre)

    try:
        e = releve("e0", 150)
        dit("fenêtres", poste.siennes("SDL_app"))
        verifie("au départ, « Journal » est devant, sans prendre le clavier", poste.devant() == "Banc des fenêtres" and poste.ordre()[0] == "Journal", devant=poste.devant(), ordre=poste.ordre(), fenetre=e["apart"]["Journal"]["window"])
        poste.photo(h("Banc des fenêtres")["h"], os.path.join(dossier, "1-programme.png"))
        poste.photo(h("Journal")["h"], os.path.join(dossier, "2-journal.png"))
        poste.presse(*zone(e, "Journal", "e_mode"))
        e = releve("e1")
        mode = e["apart"]["Journal"]["said"]["e_mode"]
        verifie("le premier clic dans « Journal » y agit, et lui donne le clavier", (mode, e["active"], poste.devant()) == ("vrai", "Journal", "Journal"), mode=mode, active=e["active"], devant=poste.devant())
        poste.pose(h("Journal")["h"], *(poste.ailleurs() or [(20, 40)])[0][:2], 0, 0)   # sur l'autre écran, elle en prend l'échelle
        e = releve("e2")
        avant = ou(e)
        dit("menée ailleurs", json.dumps(e["apart"]["Journal"]["window"], ensure_ascii=False), h("Journal"))
        poste.photo(h("Journal")["h"], os.path.join(dossier, "3-ailleurs.png"))
        poste.touches(h("Journal")["h"], "Alt+F4")
        e = releve("e3")
        verifie("Alt+F4 la ferme, et rend le clavier à celle du programme", e["apart"] == {} and poste.devant() == "Banc des fenêtres", devant=poste.devant())
        poste.presse(*zone(e, "", "c_journalise"))
        e = releve("e4")
        verifie("rouverte, elle est où on l'avait menée, à la même taille", all(abs(a - b) <= 1 for a, b in zip(ou(e), avant)), avant=avant, apres=ou(e))
        poste.presse(*zone(e, "", "c_equipe"))
        e = releve("e5")
        verifie("« Outils » s'ouvre", sorted(e["apart"]) == ["Journal", "Outils"], fenetre=e["apart"]["Outils"]["window"], ordre=poste.ordre())
        poste.photo(h("Outils")["h"], os.path.join(dossier, "4-outils.png"))
        poste.presse(*zone(e, "", "c_devant"))
        e = releve("e6")
        verifie("« Mettre au premier plan »", poste.devant() == "Journal", devant=poste.devant(), ordre=poste.ordre())
        poste.presse(*zone(e, "Journal", "Interroge"))
        e = releve("e7")
        verifie("« Question », une modale, s'ouvre dans la fenêtre du programme, qui passe devant", poste.devant() == "Banc des fenêtres", devant=poste.devant(), ordre=poste.ordre())
        poste.photo(h("Banc des fenêtres")["h"], os.path.join(dossier, "5-modale.png"))
        poste.ferme(h("Banc des fenêtres")["h"])
        limite = time.time() + 15
        while p.poll() is None and time.time() < limite:
            time.sleep(0.05)
        verifie("sa croix ferme tout, et le programme finit", p.poll() == 0 and not poste.siennes("SDL_app"), code=p.poll())
    finally:
        if p.poll() is None:
            p.kill()
    return rates


# --- le poste -----------------------------------------------------------------------------------------------------------------------

def windows(racine):
    """Le poste de Windows, par son API : les gestes et les images sont ceux de tests/natif_fenetre.py. racine : le dossier des
    essais ; une fenêtre est à eux quand la ligne de commande de son programme le nomme — l'exécutable, ou le profil du navigateur."""
    import ctypes
    from ctypes import wintypes

    import natif_fenetre as n
    u32, P, Entree, Quoi, Souris, Clavier = n.u32, n.P, n.Entree, n.Quoi, n.Souris, n.Clavier
    dwm = ctypes.WinDLL("dwmapi")
    u32.GetDpiForWindow.argtypes = [ctypes.c_void_p]
    u32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]

    def executable(pid):
        """Le chemin d'un programme : Wine ne dit pas la ligne de commande."""
        h, taille, nom = n.k32.OpenProcess(0x1000, False, pid), wintypes.DWORD(1024), ctypes.create_unicode_buffer(1024)
        if h:
            n.k32.QueryFullProcessImageNameW(P(h), 0, nom, ctypes.byref(taille))
            n.k32.CloseHandle(P(h))
        return nom.value

    class Poste:
        Revenu = n.Revenu
        env = {"FILAIRE_IHM_BROWSER": ""}                               # celui que le programme trouve
        options = []

        def __init__(self):
            self.main = n.Gestes(None)
            n.k32.SetThreadExecutionState(0x80000003)                   # l'écran reste allumé tant que l'essai tourne ; aucun réglage ne change

        def libre(self, calme):
            return n.calme() >= calme and not n.occupe()

        def pourquoi(self):
            return n.occupe() or "quelqu'un s'en sert"

        def reprend(self):
            self.main.envoie(Entree(0, Quoi(mi=Souris(1, 0, 0, 1, 0, 0))))   # un écran éteint se rallume
            time.sleep(1)
            if n.occupe():
                raise n.Revenu()
            self.main = n.Gestes(None)

        def surveille(self):
            self.main.surveille()

        def toutes(self, classe):
            trouve = []

            @ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p)
            def une(h, _):
                voilee = wintypes.DWORD()                               # Windows en garde au-dessus de tout, que personne ne voit
                dwm.DwmGetWindowAttribute(P(h), 14, ctypes.byref(voilee), 4)
                if u32.IsWindowVisible(P(h)) and not voilee.value and (not classe or n.classe(h) == classe):
                    trouve.append(h)
                return True
            u32.EnumWindows(une, None)
            return trouve                                               # du premier plan vers le fond

        def titre(self, h):
            b = ctypes.create_unicode_buffer(512)
            u32.GetWindowTextW(P(h), b, 512)
            return b.value

        def marque(self):
            limite = time.time() + 10
            while self.siennes() or self.siennes("SDL_app"):
                assert time.time() < limite, "des fenêtres de la partie d'avant sont encore là"
                time.sleep(0.1)

        def sienne(self, h):
            """Cette fenêtre est-elle celle d'un programme de l'essai, ou du navigateur qu'il a lancé ? Toute autre est à l'utilisateur."""
            pid = wintypes.DWORD()
            u32.GetWindowThreadProcessId(P(h), ctypes.byref(pid))
            return racine.lower() in (n.ligne_de_commande(pid.value) or executable(pid.value)).lower()

        def siennes(self, classe="Chrome_WidgetWin_1"):
            rend = []
            for h in self.toutes(classe):
                if not self.sienne(h) or not self.titre(h):
                    continue
                x0, y0, x1, y1 = n.rectangle(h)
                page = u32.FindWindowExW(P(h), None, "Chrome_RenderWidgetHostHWND", None)
                r = n.rectangle(page) if page else (0, 0, 0, 0)
                rend.append({"h": h, "titre": self.titre(h), "cadre": (x0, y0, x1 - x0, y1 - y0), "page": (r[2] - r[0], r[3] - r[1]), "ppp": u32.GetDpiForWindow(P(h)),
                             "agrandie": bool(u32.IsZoomed(P(h))), "reduite": bool(u32.IsIconic(P(h)))})
            return rend

        def devant(self):
            h = u32.GetForegroundWindow()
            return self.titre(h) if h and self.sienne(h) else f"(une autre : {n.classe(h) if h else 'aucune'})"

        def ordre(self):
            """Les fenêtres du programme, du premier plan vers le fond ; « … » : celles d'un autre, qui les couvrent."""
            rend = []
            for h in self.toutes(""):
                nom = self.titre(h) if self.sienne(h) else ("" if n.classe(h) in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Progman", "WorkerW") else "…")
                if nom and not (nom == "…" and rend[-1:] == ["…"]):
                    rend.append(nom)
            return rend

        def ailleurs(self):
            """Une place sur chacun des autres écrans, en pixels : (x, y, largeur, hauteur) d'une fenêtre."""
            rend = []

            @ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
            def un(ecran, _dc, _r, _):
                infos = (wintypes.DWORD * 10)()
                infos[0] = 40
                u32.GetMonitorInfoW(P(ecran), infos)
                x, y = struct.unpack("2i", bytes(infos)[4:12])
                if not infos[9] & 1:                                    # pas le principal
                    rend.append((x + 300, y + 200, 620, 420))
                return True
            u32.EnumDisplayMonitors(None, None, un, None)
            return rend

        def active(self, h):
            self.main.surveille()
            self.main.fenetre = h
            self.main.devant()

        def clic(self, h, prise, x, y):
            self.main.fenetre = h
            self.main.clique(prise, x, y)

        def presse(self, x, y):
            """Un clic à cette place de l'écran, sans rien mettre devant d'abord."""
            self.main.surveille()
            for ecart in (12, 5, 0):                                    # comme une main : la fenêtre voit la souris venir
                self.main.souris = round(x) - ecart, round(y) - ecart
                u32.SetCursorPos(*self.main.souris)
                self.main.envoie(Entree(0, Quoi(mi=Souris(0, 0, 0, 1, 0, 0))))
            time.sleep(0.15)
            dessous = u32.GetAncestor(P(u32.WindowFromPoint(wintypes.POINT(*self.main.souris))), 2)
            assert dessous and self.sienne(dessous), "une autre fenêtre est sous la souris"
            self.main.envoie(Entree(0, Quoi(mi=Souris(0, 0, 0, 2, 0, 0))), Entree(0, Quoi(mi=Souris(0, 0, 0, 4, 0, 0))))

        def touches(self, h, _):
            """Alt+F4, une fois la fenêtre devant : elle, et elle seule."""
            self.active(h)
            assert u32.GetForegroundWindow() == h
            self.main.envoie(*(Entree(1, Quoi(ki=Clavier(vk, u32.MapVirtualKeyW(vk, 0), sens, 0, 0))) for vk, sens in ((0x12, 0), (0x73, 0), (0x73, 2), (0x12, 2))))

        def pose(self, h, x, y, w, t):
            u32.SetWindowPos(P(h), None, x, y, w, t, 0x0014 | (0 if w else 0x0001))   # ni l'ordre ni le clavier ne changent

        def reduit(self, h):
            u32.ShowWindow(P(h), 6)

        def rouvre(self, h):
            u32.ShowWindow(P(h), 9)

        def ferme(self, h):
            u32.PostMessageW(P(h), 0x0010, None, None)

        def ferme_tout(self):
            for f in [*self.siennes(), *self.siennes("SDL_app")]:
                self.ferme(f["h"])

        def photo(self, h, chemin):
            n.photo(h, chemin)

    return Poste()


def premiere_fois(exe, bureau, dossier):
    """Un programme neuf, sans fenêtre, jusqu'à ce qu'il réponde : en combien de temps."""
    from test_ihm_transport import Ihm
    debut = time.time()
    if bureau:
        r = subprocess.run([exe], cwd=dossier, stdin=subprocess.DEVNULL, capture_output=True, timeout=300, env={**os.environ, "SDL_VIDEO_DRIVER": "dummy", "FILAIRE_BUREAU_SCRIPT": "attendre:300;fermer"})
        return f"{time.time() - debut:.1f} s, code {r.returncode} {r.stderr.decode('utf-8', 'replace')[-300:]}"
    i = Ihm(exe, bonjour=False, adresse=False)
    try:
        i.lit_adresse(300)
        return f"{time.time() - debut:.1f} s"
    finally:
        i.tue()


def principal(args, poste=None):
    quoi, args = (args or [""])[0], args[1:]
    options = {"--dossier": os.path.join(os.path.dirname(RACINE), "essais"), "--calme": "20", "--patience": "1800"}
    while args and args[0] in options:
        options[args[0]] = args[1]
        args = args[2:]
    racine = os.path.abspath(options["--dossier"])
    exe = ".exe" if os.name == "nt" else ""
    os.environ.setdefault("FILAIRE", os.path.join(RACINE, "filaire-console" + exe))
    os.environ.setdefault("FILAIRE_DEV", "0")
    projets, tmp = os.path.join(racine, "projets"), os.path.join(racine, "tmp")
    os.makedirs(tmp, exist_ok=True)
    if os.name == "nt":
        os.environ.update(TEMP=tmp, TMP=tmp, LOCALAPPDATA=os.path.join(racine, "local"), APPDATA=os.path.join(racine, "roaming"))

    def chemin(nom):
        return os.path.join(projets, nom, "build", "bin", nom + exe)

    if quoi == "preparer":
        from test_core import cli
        from test_fenetres_ihm import EXEMPLE, programme_du_banc
        shutil.rmtree(projets, ignore_errors=True)
        os.makedirs(projets)
        for nom, reglages in [*PROGRAMMES.values(), ("DemoVueFenetres", None)]:
            debut = time.time()
            d = programme_du_banc(projets, nom, **reglages) if reglages is not None else shutil.copytree(EXEMPLE, os.path.join(projets, nom))
            code, out = cli("build", d)
            print(nom, "compilé" if code == 0 else "NE COMPILE PAS", round(time.time() - debut), "s ;", len(re.findall("warning|attention", out)), "avertissements", flush=True)
            if code:
                print(out[-3000:], flush=True)
                return 1
            print("    lancé une première fois, sans fenêtre :", premiere_fois(chemin(nom), nom == "Bureau", tmp), flush=True)
        return 0
    if quoi != "jouer":
        print(__doc__)
        return 2
    poste = poste or windows(racine)
    rates = []
    for partie in args or ["exemple", "vue", "face", "agrandie", "bureau"]:
        dossier = os.path.join(racine, time.strftime(partie + "-%H%M%S"))
        os.makedirs(dossier)
        journal = open(os.path.join(dossier, "rapport.txt"), "w", encoding="utf-8")

        def dit(*mots, journal=journal):
            ligne = time.strftime("%H:%M:%S  ") + " ".join(map(str, mots))
            print(ligne, flush=True)
            journal.write(ligne + "\n")
            journal.flush()

        limite = time.time() + float(options["--patience"])
        while not poste.libre(float(options["--calme"])):
            if time.time() > limite:
                dit("jamais libre :", poste.pourquoi())
                return 3
            time.sleep(1)
        dit("=====", partie)
        e = None
        try:
            poste.reprend()
            if partie == "bureau":
                rates += joue_bureau(poste, chemin("Bureau"), dossier, dit)
            else:
                nom = PROGRAMMES[partie][0] if partie in PROGRAMMES else "DemoVueFenetres"
                e = Essai(poste, chemin(nom), dossier, dit)
                {"exemple": joue_exemple, "agrandie": joue_agrandie}.get(partie, joue_banc)(e, partie == "vue")
        except poste.Revenu:
            dit("arrêté : quelqu'un se sert du poste")
            return 2
        except Exception:
            rates.append(partie)
            dit("RATÉ\n" + traceback.format_exc()[-3000:])
        finally:
            if e:
                rates += e.rates
                e.range()
                dit("ce que dit le programme :", [x for x in e.i.erreurs if "DevTools" not in x][-6:])
            journal.close()
    print("total :", "tout est bon" if not rates else f"{len(rates)} ratés : {rates}", flush=True)
    return 1 if rates else 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
