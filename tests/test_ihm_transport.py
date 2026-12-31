"""L'IHM d'un programme, au plus près (0.61) : ce que resources/panel_transport.cpp fait pour un programme qui a sa
fenêtre, par le banc tests/banc_ihm.cpp, un petit programme écrit à la main. Les essais jouent la page.

Ce que la page voit : l'adresse et ses fichiers ; le diagramme qui attend la page pour partir ; l'état et les réglages,
comme en mode labo ; la trace que la page demande ; la fermeture de la fenêtre (la dernière page qui s'en va, une page
qui se recharge, deux pages, le navigateur qui s'arrête ou qui passe la main) ; la commande d'arrêt ; la fin du
diagramme, la fenêtre qui reste ou se ferme, l'erreur que rien n'attrape ; les boîtes de dialogue et les demandes de
la console ; un navigateur lancé, introuvable, remplacé par celui du système. Puis des fautes posées dans la source, que
ces essais doivent voir, et le tout sous ASan et UBSan.

    python3 -m pytest tests/test_ihm_transport.py
"""
import http.client
import json
import os
import re
import signal
import stat
import subprocess
import threading
import time

import pytest

from harness import ROOT, verifie_la_fermeture

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
BANC = os.path.join(HERE, "banc_ihm.cpp")
TRANSPORT = os.path.join(RESOURCES, "panel_transport.cpp")
PANNEAU = os.path.join(RESOURCES, "fl_panel.h")
LIAISON = os.path.join(RESOURCES, "link_transport.cpp")
FENETRE = os.path.join(RESOURCES, "ihm_transport.cpp")
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]
ASAN = ["-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined"]

posix = pytest.mark.skipif(os.name == "nt", reason="le faux navigateur est un script du shell")


def compile_(d, name, *flags, transport=TRANSPORT, includes=(RESOURCES,), compiler="g++"):
    exe = os.path.join(str(d), name)
    inc = [x for i in includes for x in ("-I", i)]
    r = subprocess.run([compiler, "-std=c++17", *flags, *inc, "-o", exe, BANC, transport, LIAISON, FENETRE, "-pthread"], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_ihm"), "banc_ihm", "-O1", *WARNINGS)


@pytest.fixture(scope="module")
def banc_asan(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_ihm_asan"), "banc_ihm_asan", *ASAN)


class Ihm:
    """Un banc lancé, et la page que l'essai joue : son adresse, ce qu'elle a lu."""

    def __init__(self, exe, *args, env=None, bonjour=True, traced=None, dialogs=True, adresse=True):
        e = dict(os.environ)
        e["FILAIRE_IHM_BROWSER"] = "aucun"
        e.update(env or {})
        self.p = subprocess.Popen([exe, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, env=e)
        self.sorties, self.erreurs = [], []
        self._fils = [threading.Thread(target=self._pompe, args=(flux, ou), daemon=True) for flux, ou in ((self.p.stdout, self.sorties), (self.p.stderr, self.erreurs))]
        for f in self._fils:
            f.start()
        self.port, self.jeton = 0, ""
        self.version, self.valeurs, self.fini, self.code, self.dernier = 0, {}, False, None, {}
        self.page = "p1"                # la page que l'essai joue : celle qui s'est présentée la dernière
        if adresse:
            self.lit_adresse()
        if bonjour:
            assert self.bonjour("p1", traced=traced, dialogs=dialogs) == (200, {"ok": True})

    @staticmethod
    def _pompe(flux, ou):
        for ligne in flux:
            ou.append(ligne.rstrip("\n"))

    def lit_adresse(self, delai=20):
        """L'adresse que le banc écrit quand aucune fenêtre ne s'ouvre : « IHM : http://127.0.0.1:port/?t=jeton »."""
        limite = time.time() + delai
        while time.time() < limite:
            for ligne in list(self.erreurs):
                m = re.fullmatch(r"IHM : http://127\.0\.0\.1:(\d+)/\?t=([0-9a-f]{32})", ligne)
                if m:
                    self.port, self.jeton = int(m.group(1)), m.group(2)
                    return
            assert self.p.poll() is None, (self.p.returncode, self.erreurs)
            time.sleep(0.005)
        raise AssertionError("le banc n'a pas dit son adresse : " + repr(self.erreurs))

    def adresse(self, url):
        """L'adresse donnée au navigateur."""
        m = re.fullmatch(r"http://127\.0\.0\.1:(\d+)/\?t=([0-9a-f]{32})", url)
        assert m, url
        self.port, self.jeton = int(m.group(1)), m.group(2)

    def brut(self, methode, chemin, corps=None, hote=None, delai=30):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=delai)
        c.request(methode, chemin, body=corps, headers={"Host": hote} if hote else {})
        r = c.getresponse()
        donnees = r.read()
        c.close()
        return r.status, r.getheader("Content-Type"), donnees

    def demande(self, methode, chemin, corps=None, **k):
        code, _, donnees = self.brut(methode, chemin, corps if isinstance(corps, (str, bytes)) or corps is None else json.dumps(corps), **k)
        return code, json.loads(donnees.decode("utf-8"))

    def bonjour(self, page="p1", traced=None, dialogs=True, n=None):
        """n : le rang que la page donne à ce message (elle numérote bonjour, demandes d'état et au revoir) ; sans lui,
        c'est l'ordre d'arrivée qui compte."""
        self.page = page
        corps = {"page": page, "dialogs": dialogs}
        if traced is not None:
            corps["traced"] = traced
        if n is not None:
            corps["n"] = n
        return self.demande("POST", f"/hello?t={self.jeton}", corps)

    def au_revoir(self, page=None, n=None):
        corps = {"page": self.page if page is None else page}
        if n is not None:
            corps["n"] = n
        return self.demande("POST", f"/bye?t={self.jeton}", corps)

    def etat(self, since=None, page=None, delai=30, n=None):
        page = self.page if page is None else page
        code, st = self.demande("GET", f"/state?since={self.version if since is None else since}&t={self.jeton}" + (f"&page={page}" if page else "")
                                + (f"&n={n}" if n is not None else ""), delai=delai)
        assert code == 200, (code, st)
        self.valeurs.update(st["values"])
        self.version, self.fini, self.code, self.dernier = st["version"], st["done"], st["code"], st
        return st

    def regle(self, ident, valeur):
        return self.demande("POST", f"/set?t={self.jeton}", {"id": ident, "value": valeur})

    def repond(self, ident, bouton, texte=None):
        corps = {"id": ident, "button": bouton}
        if texte is not None:
            corps["text"] = texte
        return self.demande("POST", f"/answer?t={self.jeton}", corps)

    def attend(self, condition, delai=15):
        """Relit l'état jusqu'à ce que la condition soit vraie de ce que la page a lu."""
        limite = time.time() + delai
        while time.time() < limite:
            self.etat()
            if condition(self):
                return self
        raise AssertionError(("pas à temps", self.valeurs, self.dernier))

    def boite(self, delai=15):
        """La boîte de dialogue que le banc montre."""
        return self.attend(lambda i: "dialog" in i.dernier, delai).dernier["dialog"]

    def tourne(self, delai=0.4):
        """Le banc tourne-t-il encore après ce délai ?"""
        try:
            self.p.wait(delai)
            return False
        except subprocess.TimeoutExpired:
            return True

    def sortie(self, delai=15):
        """Attend la fin du banc, et rend son code de sortie."""
        try:
            code = self.p.wait(delai)
        except subprocess.TimeoutExpired:
            self.tue()
            raise AssertionError(("le banc ne s'est pas arrêté", self.sorties, self.erreurs))
        for f in self._fils:
            f.join(5)
        return code

    def tue(self):
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait(10)


@pytest.fixture
def lance(banc):
    """Lance le banc ; ce qui tourne encore à la fin de l'essai est arrêté."""
    lances = []

    def lanceur(*args, exe=None, **k):
        lances.append(Ihm(exe or banc, *args, **k))
        return lances[-1]

    yield lanceur
    for i in lances:
        i.tue()


VITE = {"FILAIRE_IHM_GRACE_MS": "300", "FILAIRE_IHM_GONE_MS": "300"}


# ----------------------------------------------------------------------------------------------------------------------
# L'adresse, les fichiers de la page
# ----------------------------------------------------------------------------------------------------------------------

def verifie_fichiers(lance):
    i = lance("--tours=2", bonjour=False)
    assert i.brut("GET", "/") == (200, "text/html; charset=utf-8", b'<!DOCTYPE html>\n<html lang="fr"><title>Banc</title><p>La page du banc.</p></html>\n')
    assert i.brut("GET", f"/?t={i.jeton}")[0] == 200            # l'adresse donnée à la fenêtre
    assert i.brut("GET", "/index.html")[0] == 200
    assert i.brut("GET", "/js/un.js") == (200, "text/javascript; charset=utf-8", b"export const un = 1;\n")
    assert i.brut("GET", "/style.css")[1] == "text/css; charset=utf-8"
    assert i.brut("GET", "/panel.json")[1] == "application/json; charset=utf-8"
    # Un fichier qui n'est pas du texte arrive octet pour octet, zéro compris.
    assert i.brut("GET", "/image.png") == (200, "image/png", bytes([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0x00, 0xFF]))
    for inconnu in ("/rien.js", "/js/", "/js", "/../banc_ihm.cpp", "/js/../index.html", "/index.html/", "//index.html", "/INDEX.HTML"):
        assert i.demande("GET", inconnu) == (404, {"ok": False, "error": "adresse inconnue"}), inconnu
    assert i.demande("POST", "/index.html", "x")[0] == 405
    assert i.demande("DELETE", "/")[0] == 405


def test_fichiers_de_la_page(lance):
    verifie_fichiers(lance)


def verifie_long_fichier(lance):
    verifie_la_fermeture(lance("--tours=2", bonjour=False).port, "/long.bin", "/js/un.js")


def test_la_fin_d_un_long_fichier(lance):
    """La page lit un long fichier en entier avant que le programme ferme la liaison."""
    verifie_long_fichier(lance)


def verifie_jeton_et_hote(lance):
    i = lance("--tours=2", bonjour=False)
    # Les fichiers se donnent sans jeton ; le reste, non. Et rien à qui ne parle pas à cette machine par son adresse.
    for chemin in ("/state?since=0", "/state?since=0&t=faux", f"/state?since=0&t={i.jeton}x"):
        assert i.demande("GET", chemin) == (403, {"ok": False, "error": "jeton refusé"}), chemin
    for chemin in ("/hello", "/bye", "/answer", "/front", "/set"):
        assert i.demande("POST", chemin, {"page": "p1"}) == (403, {"ok": False, "error": "jeton refusé"}), chemin
        assert i.demande("POST", chemin + "?t=" + "0" * 32, {"page": "p1"})[0] == 403
    for hote in ("exemple.org", f"exemple.org:{i.port}", "127.0.0.1", f"127.0.0.1:{i.port + 1}", f"[::1]:{i.port}"):
        assert i.demande("GET", "/", hote=hote) == (403, {"ok": False, "error": "hôte refusé"}), hote
        assert i.demande("POST", f"/hello?t={i.jeton}", {"page": "p1"}, hote=hote)[0] == 403
    assert i.brut("GET", "/", hote=f"localhost:{i.port}")[0] == 200
    for chemin in ("/hello", "/bye", "/answer", "/front"):
        assert i.demande("GET", f"{chemin}?t={i.jeton}") == (405, {"ok": False, "error": "méthode non permise"}), chemin
    assert i.demande("POST", f"/state?since=0&t={i.jeton}", "x")[0] == 405
    # Rien de tout cela n'a présenté de page : le diagramme attend toujours.
    assert i.sorties == []


def test_jeton_et_hote(lance):
    verifie_jeton_et_hote(lance)


def test_jeton_tire_au_sort(lance):
    jetons = {lance("--tours=1", bonjour=False).jeton for _ in range(4)}
    assert len(jetons) == 4 and all(re.fullmatch(r"[0-9a-f]{32}", j) for j in jetons)


# ----------------------------------------------------------------------------------------------------------------------
# Le départ : le diagramme attend la page
# ----------------------------------------------------------------------------------------------------------------------

def verifie_attend_la_page(lance):
    i = lance("--tours=3", bonjour=False)
    assert i.tourne(0.4) and i.sorties == []                    # ni départ, ni fin : personne ne regarde encore
    assert i.bonjour() == (200, {"ok": True})
    i.attend(lambda p: p.fini)
    assert i.sorties == ["banc : départ", "banc : fin"] and i.valeurs["tours"] == 3 and i.valeurs["onde"] == 3.0


def test_le_diagramme_attend_la_page(lance):
    verifie_attend_la_page(lance)


def verifie_pas_de_page(lance):
    i = lance("--tours=3", bonjour=False, env={"FILAIRE_IHM_FIRST_MS": "300"})
    assert i.sortie() == 3
    assert i.sorties == ["banc : pas de fenêtre"]
    assert any("sa page ne s'est pas présentée" in ligne and ligne.startswith("Banc d'IHM : ") for ligne in i.erreurs), i.erreurs


def test_la_page_ne_vient_pas(lance):
    verifie_pas_de_page(lance)


def test_bonjour_mal_dit(lance):
    i = lance(bonjour=False)
    assert i.demande("POST", f"/hello?t={i.jeton}", "pas du json") == (200, {"ok": False, "error": "la demande n'est pas un objet JSON"})
    for corps in ({}, {"page": ""}, {"page": 3}, {"page": "x" * 65}, {"traced": {"onde": 8}}):
        assert i.demande("POST", f"/hello?t={i.jeton}", corps) == (200, {"ok": False, "error": "la page ne dit pas qui elle est"}), corps
    assert i.demande("POST", f"/bye?t={i.jeton}", "[1]")[1]["ok"] is False
    assert i.au_revoir("inconnue") == (200, {"ok": True})        # personne de ce nom : sans effet
    assert i.tourne(0.3) and i.sorties == []                    # aucune page ne s'est présentée
    # Une trace mal dite n'empêche pas la page d'entrer.
    assert i.demande("POST", f"/hello?t={i.jeton}", {"page": "p1", "traced": [1, 2], "dialogs": "oui"}) == (200, {"ok": True})
    i.attend(lambda p: p.valeurs.get("tours", 0) > 2)


def test_mettre_devant_une_autre_fenetre(lance):
    """La page demande au programme de mettre devant une autre fenêtre qu'elle a ouverte, par son titre. Sous Linux, il ne le peut
    pas, et le dit (tests/test_fenetre.py et tests/test_windows.py le jouent pour Windows). Une demande sans titre ne vaut rien."""
    i = lance()
    for corps in ("pas du json", {}, {"title": 3}):
        assert i.demande("POST", f"/front?t={i.jeton}", corps) == (200, {"ok": False, "error": "la demande ne dit pas quelle fenêtre mettre devant"}), corps
    assert i.demande("POST", f"/front?t={i.jeton}", {"title": "Journal"}) == (200, {"ok": False, "error": "le programme ne peut pas la mettre devant"})
    i.attend(lambda p: p.valeurs.get("tours", 0) > 2)


# ----------------------------------------------------------------------------------------------------------------------
# L'état, les réglages, la trace
# ----------------------------------------------------------------------------------------------------------------------

def verifie_valeurs(lance):
    i = lance()
    st = i.etat(0)
    assert set(st["values"]) == {"gain", "stop", "tours", "onde", "dit"} and st["values"]["gain"] == 1 and st["done"] is False
    assert "dialog" not in st and "error" not in st and "closing" not in st and "trails" not in st
    res = i.regle("gain", 2.5)
    assert res[0] == 200 and res[1]["ok"] is True
    i.attend(lambda p: p.valeurs["gain"] == 2.5 and p.valeurs["tours"] > 0 and p.valeurs["onde"] == 2.5 * p.valeurs["tours"])
    assert i.regle("tours", 3)[1]["ok"] is False                 # un indicateur ne se règle pas
    assert i.regle("stop", True)[1]["ok"] is True
    i.attend(lambda p: p.fini)
    assert i.code == 0 and i.sorties == ["banc : départ", "banc : arrêt demandé", "banc : fin"]


def test_etat_et_reglages(lance):
    verifie_valeurs(lance)


def verifie_trace(lance):
    i = lance(traced={"onde": 16, "tours": 0, "dit": 8, "inconnu": 4})
    i.attend(lambda p: p.valeurs.get("tours", 0) >= 40)
    st = i.etat(0)
    onde, tours = st["trails"]["onde"], st["trails"]["tours"]
    assert set(st["trails"]) == {"onde", "tours"}                # un texte ne se trace pas
    # Seize points gardés (t, v, t, v…) ; quinze si une écriture vient de passer : elle a pris la place du plus ancien, et
    # ne se lira qu'avec l'état suivant.
    assert len(onde["p"]) in (30, 32) and onde["at"] >= 24
    assert len(tours["p"]) <= 2 * 1024
    assert tours["at"] == 0 and tours["p"][1::2] == list(range(1, len(tours["p"]) // 2 + 1))   # 1 024 d'office : tout y est
    temps = onde["p"][0::2]
    assert temps == sorted(temps) and temps[0] > 0
    # La page se recharge, et redit ce qu'elle trace : la trace continue, elle ne repart pas de zéro.
    assert i.au_revoir()[1] == {"ok": True}
    assert i.bonjour("p2", traced={"onde": 16, "tours": 0}) == (200, {"ok": True})
    suite = i.etat(0, page="p2")["trails"]
    assert suite["tours"]["at"] == 0 and len(suite["tours"]["p"]) >= len(tours["p"]) and suite["onde"]["at"] >= onde["at"]
    assert suite["tours"]["p"][1:len(tours["p"]):2] == tours["p"][1::2]
    # Une autre longueur : la trace repart, à cette longueur.
    assert i.bonjour("p2", traced={"onde": 4}) == (200, {"ok": True})
    i.attend(lambda p: len(p.dernier.get("trails", {}).get("onde", {}).get("p", [])) > 0, 5)
    assert len(i.etat(0, page="p2")["trails"]["onde"]["p"]) <= 8


def test_trace_demandee_par_la_page(lance):
    verifie_trace(lance)


NAISSANCES = 6


def verifie_naissances(lance):
    i = lance("--naissances")
    i.attend(lambda p: p.valeurs.get("tours", 0) >= 3)
    for k in range(1, NAISSANCES + 1):
        # 50 ms : plus que la cadence des états (un tous les 33 ms). La demande qui suit ne doit pas y être retenue : il
        # faut qu'elle passe d'un trait du verrou à l'état qu'elle rassemble, devant la commande qui attend derrière elle.
        time.sleep(0.05)
        reglage = threading.Thread(target=i.regle, args=("verrou", k), daemon=True)
        reglage.start()
        # 20 ms : le réglage est arrivé au banc, qui retient son verrou 100 ms ; la demande d'état vient s'y ranger.
        time.sleep(0.02)
        i.etat()
        reglage.join(15)
        assert not reglage.is_alive(), k
        # La commande née derrière cette demande : l'état suivant la porte, à sa valeur de départ.
        i.attend(lambda p: p.valeurs.get(f"ne{k}") == 7, 3)
    assert i.regle("ne1", 12)[1]["ok"] is True and i.etat(0)["values"]["ne1"] == 12
    assert i.regle("stop", True)[1]["ok"] is True
    i.attend(lambda p: p.fini)


def test_une_commande_qui_nait_en_route_arrive_a_la_page(lance):
    """Une commande qui naît pendant que le programme tourne — une variable locale, au départ du diagramme ou d'un sous-VI —
    est dite à la page par l'état qui suit, même quand une demande d'état se rassemble à l'instant où elle s'inscrit : le
    banc range chaque naissance derrière une demande qui attend le verrou des emplacements (tests/banc_ihm.cpp, Latch).
    Une variable qui prenait sa version avant de s'inscrire (jusqu'à la 0.62) n'arrivait alors jamais : l'état rassemblé
    sans elle portait déjà sa version, et la page ne redemande que ce qui a changé depuis."""
    verifie_naissances(lance)


# ----------------------------------------------------------------------------------------------------------------------
# La fermeture de la fenêtre
# ----------------------------------------------------------------------------------------------------------------------

def verifie_fermeture(lance):
    i = lance(env=VITE)
    i.attend(lambda p: p.valeurs.get("tours", 0) > 3)
    debut = time.time()
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 0                                       # la fenêtre fermée arrête le programme
    assert 0.25 < time.time() - debut < 5
    assert i.sorties == ["banc : départ"]                        # sur-le-champ : son diagramme n'a pas fini


def test_la_fermeture_arrete_le_programme(lance):
    verifie_fermeture(lance)


def verifie_rechargement(lance):
    i = lance(env={"FILAIRE_IHM_GRACE_MS": "1200"})
    i.attend(lambda p: p.valeurs.get("tours", 0) > 3)
    # La page se recharge : elle part, puis revient sous un autre nom, avant la fin du délai de grâce.
    assert i.au_revoir("p1") == (200, {"ok": True})
    time.sleep(0.3)
    assert i.bonjour("p2") == (200, {"ok": True})
    assert i.tourne(1.6)
    avant = i.etat(0, page="p2")["values"]["tours"]
    i.attend(lambda p: p.valeurs["tours"] > avant)
    assert i.au_revoir("p2") == (200, {"ok": True})
    assert i.sortie() == 0


def test_une_page_qui_se_recharge(lance):
    verifie_rechargement(lance)


def verifie_page_qui_reparle(lance):
    i = lance(env={"FILAIRE_IHM_GRACE_MS": "600"})
    i.attend(lambda p: p.valeurs.get("tours", 0) > 3)
    assert i.au_revoir() == (200, {"ok": True})
    # Elle a dit au revoir un peu vite : elle demande encore l'état, elle est donc là.
    for _ in range(8):
        i.etat(0)
        time.sleep(0.15)
    assert i.tourne(0.2)
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 0


def test_une_page_qui_reparle_est_la(lance):
    verifie_page_qui_reparle(lance)


def verifie_deux_pages(lance):
    i = lance(env=VITE)
    assert i.bonjour("p2") == (200, {"ok": True})
    assert i.au_revoir("p1") == (200, {"ok": True})
    assert i.tourne(0.9)                                         # il en reste une : p2
    assert i.au_revoir("p1") == (200, {"ok": True})              # un second au revoir de la même : sans effet
    assert i.tourne(0.6)
    assert i.au_revoir("p2") == (200, {"ok": True})
    assert i.sortie() == 0


def test_deux_pages(lance):
    verifie_deux_pages(lance)


# Une page numérote ce qu'elle dit de sa présence : chaque message a sa liaison, et son fil dans le programme ; parti avant
# un autre, il peut être traité après lui. Le dernier mot d'une page est celui du plus grand rang.

def verifie_retardataire(lance):
    i = lance(bonjour=False, env=VITE)
    assert i.bonjour("p1", n=0) == (200, {"ok": True})
    assert i.etat(0, n=1)["done"] is False
    debut = time.time()
    assert i.au_revoir(n=3) == (200, {"ok": True})
    # La demande de rang 2, partie avant l'au revoir, est traitée après lui : elle est servie, et ne ramène pas la page.
    assert "tours" in i.etat(0, n=2)["values"]
    assert i.sortie(6) == 0
    assert 0.25 < time.time() - debut < 5


def test_une_demande_partie_avant_l_au_revoir_ne_ramene_pas_la_page(lance):
    verifie_retardataire(lance)


def verifie_au_revoir_retardataire(lance):
    i = lance(bonjour=False, env=VITE)
    assert i.bonjour("p1", n=0) == (200, {"ok": True})
    i.etat(0, n=2)
    # Cet au revoir est parti avant la demande de rang 2 : la page a reparlé depuis, elle est là.
    assert i.au_revoir(n=1) == (200, {"ok": True})
    assert i.tourne(0.9)
    # Une demande d'un rang plus grand que l'au revoir : la page est revenue (elle avait dit au revoir un peu vite).
    assert i.au_revoir(n=3) == (200, {"ok": True})
    i.etat(0, n=4)
    assert i.tourne(0.9)
    assert i.au_revoir(n=5) == (200, {"ok": True})
    assert i.sortie(6) == 0


def test_un_au_revoir_parti_avant_une_demande_ne_compte_plus(lance):
    verifie_au_revoir_retardataire(lance)


def verifie_au_revoir_avant_bonjour(lance):
    # La fenêtre fermée à peine ouverte : l'au revoir, parti après le bonjour, est traité avant lui. La page est venue, et
    # elle est partie ; son bonjour ne la ramène pas, et le programme n'attend pas une minute une page qui ne viendra plus.
    i = lance(bonjour=False, env=VITE)
    debut = time.time()
    assert i.au_revoir("p1", n=1) == (200, {"ok": True})
    assert i.bonjour("p1", n=0) == (200, {"ok": True})
    assert i.sortie(6) == 0
    assert 0.25 < time.time() - debut < 5
    # Sans rang, un au revoir d'une page inconnue ne dit rien : le programme attend toujours sa page.
    i = lance(bonjour=False, env=VITE)
    assert i.au_revoir("p1") == (200, {"ok": True})
    assert i.tourne(0.9) and i.sorties == []
    assert i.bonjour("p1") == (200, {"ok": True})
    i.attend(lambda p: p.valeurs.get("tours", 0) > 3)


def test_la_fenetre_fermee_a_peine_ouverte(lance):
    verifie_au_revoir_avant_bonjour(lance)


def test_les_rangs_des_pages_parties_sont_oublies(lance):
    """Cent pages viennent et repartent, chacune numérotant ses messages : le programme tourne toujours, et la dernière
    partie, il finit. (Les rangs gardés pour reconnaître les retardataires s'effacent une minute après le départ : ici on
    vérifie seulement qu'ils ne gênent pas.)"""
    i = lance(bonjour=False, env=VITE)
    assert i.bonjour("p0", n=0) == (200, {"ok": True})
    for k in range(1, 100):
        assert i.bonjour(f"p{k}", n=0) == (200, {"ok": True})
        assert i.au_revoir(f"p{k - 1}", n=1) == (200, {"ok": True})
    assert i.tourne(0.6)
    assert i.au_revoir("p99", n=1) == (200, {"ok": True})
    assert i.sortie(6) == 0


def test_une_page_qui_se_tait_n_est_pas_partie(lance):
    """Une fenêtre réduite peut dormir : sans au revoir, et sans navigateur dont on sache qu'il s'est arrêté, le programme tourne."""
    i = lance(env={"FILAIRE_IHM_GRACE_MS": "100", "FILAIRE_IHM_GONE_MS": "100"})
    i.attend(lambda p: p.valeurs.get("tours", 0) > 3)
    assert i.tourne(2.0)
    assert i.etat(0)["values"]["tours"] > 50


def verifie_arret_demande(lance):
    i = lance("--arret", "--menage=200", "--code=6", env=VITE)
    i.attend(lambda p: p.valeurs.get("tours", 0) > 3)
    assert i.au_revoir() == (200, {"ok": True})
    # La fermeture met « stop » à vrai : le diagramme sort de sa boucle, fait son ménage, et le programme finit de lui-même.
    assert i.sortie() == 6
    assert i.sorties == ["banc : départ", "banc : arrêt demandé", "banc : fin"]


def test_la_fermeture_met_la_commande_d_arret_a_vrai(lance):
    verifie_arret_demande(lance)


def verifie_arret_trop_long(lance):
    i = lance("--arret", "--menage=20000", "--code=6", env={**VITE, "FILAIRE_IHM_STOP_MS": "400"})
    i.attend(lambda p: p.valeurs.get("tours", 0) > 3)
    debut = time.time()
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 0                                       # le délai passé, le programme s'arrête là
    assert 0.6 < time.time() - debut < 8
    assert i.sorties == ["banc : départ", "banc : arrêt demandé"]


def test_un_menage_trop_long_est_coupe(lance):
    verifie_arret_trop_long(lance)


# ----------------------------------------------------------------------------------------------------------------------
# La fin du diagramme
# ----------------------------------------------------------------------------------------------------------------------

def verifie_fin(lance):
    i = lance("--tours=10", "--code=4", env=VITE)
    i.attend(lambda p: p.fini)
    assert i.code == 4 and i.valeurs["tours"] == 10 and "closing" not in i.dernier and "error" not in i.dernier
    # La fenêtre reste sur les résultats, et le programme avec elle.
    assert i.tourne(1.2) and i.sorties == ["banc : départ", "banc : fin"]
    # La page demande encore l'état : rien ne change, la réponse attend (elle saura ainsi quand le programme s'en va).
    debut = time.time()
    with pytest.raises(OSError):
        i.etat(delai=1.0)
    assert time.time() - debut > 0.9
    assert i.etat(0)["values"]["tours"] == 10                    # ses valeurs se relisent toujours
    assert i.regle("gain", 3.0)[1]["ok"] is True                 # une commande se règle encore, sans effet
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 4


def test_a_la_fin_la_fenetre_reste(lance):
    verifie_fin(lance)


def verifie_ferme_a_la_fin(lance):
    i = lance("--tours=10", "--code=2", "--ferme", env={"FILAIRE_IHM_GRACE_MS": "60000"})
    i.attend(lambda p: p.fini)
    assert i.dernier["closing"] is True and i.code == 2
    # La page ferme sa fenêtre : son au revoir suffit, sans délai de grâce.
    debut = time.time()
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 2 and time.time() - debut < 3


def test_la_fenetre_se_ferme_a_la_fin(lance):
    verifie_ferme_a_la_fin(lance)


def test_une_fenetre_qui_ne_se_ferme_pas(lance):
    """La page n'a pas su fermer sa fenêtre : le programme finit quand même, cinq secondes plus tard."""
    i = lance("--tours=5", "--ferme")
    i.attend(lambda p: p.fini)
    debut = time.time()
    assert i.sortie(20) == 0
    assert 4 < time.time() - debut < 12


def verifie_erreur(lance):
    i = lance("--tours=5", "--erreur", "--ferme", env=VITE)
    i.attend(lambda p: p.fini)
    assert i.dernier["error"] == "Erreur 7 : la mesure a échoué (banc)" and i.code == 1
    assert "closing" not in i.dernier                            # la fenêtre reste : on y lit l'erreur
    assert i.tourne(1.0)
    assert i.etat(0)["error"] == "Erreur 7 : la mesure a échoué (banc)"     # une page qui se recharge la relit
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 1
    assert "Erreur 7 : la mesure a échoué (banc)" in i.erreurs


def test_l_erreur_que_rien_n_attrape(lance):
    verifie_erreur(lance)


# ----------------------------------------------------------------------------------------------------------------------
# Les boîtes de dialogue
# ----------------------------------------------------------------------------------------------------------------------

def verifie_dialogues(lance):
    i = lance("--dialogues", "--tours=5", env=VITE)
    d = i.boite()
    assert d == {"id": 1, "kind": "message", "title": "Banc", "text": "Bonjour.\nLe banc commence.", "buttons": ["OK"], "value": "", "check": "", "cancel": False}
    i.attend(lambda p: p.sorties)                                                   # ce qu'il écrit, c'est un autre fil qui le lit
    assert i.sorties == ["banc : départ"] and i.valeurs["dit"] == "" and i.valeurs["tours"] == 0    # le diagramme attend
    # Elle reste là tant qu'on n'y a pas répondu, pour une page qui arrive ou se recharge.
    assert i.etat(0)["dialog"] == d and i.etat(0, page="p2")["dialog"] == d
    assert i.au_revoir("p2") == (200, {"ok": True})
    assert i.page == "p1"
    refus = {"ok": False, "error": "cette boîte n'attend plus de réponse"}
    assert i.repond(2, 0) == (200, refus) and i.repond(0, 0) == (200, refus)       # une autre boîte
    assert i.demande("POST", f"/answer?t={i.jeton}", {"button": 0})[1]["ok"] is False
    assert i.demande("POST", f"/answer?t={i.jeton}", {"id": 1})[1]["ok"] is False
    assert i.repond(1, 0) == (200, {"ok": True})
    assert i.repond(1, 0) == (200, refus)                                           # déjà répondu
    d = i.boite()
    assert d == {"id": 2, "kind": "question", "title": "Banc", "text": "Continuer ?", "buttons": ["Continuer", "Non"], "value": "", "check": "", "cancel": False}
    assert i.valeurs["dit"] == "message lu"
    assert i.repond(2, 1) == (200, {"ok": True})
    d = i.boite()
    assert d == {"id": 3, "kind": "input", "title": "", "text": "Votre nom", "buttons": ["Valider", "Annuler"], "value": "Ada", "check": "", "cancel": True}
    assert i.valeurs["dit"] == "non"
    assert i.repond(3, 0, "Grace « é » \"q\" \\ \n fin") == (200, {"ok": True})
    i.attend(lambda p: p.fini)
    assert i.valeurs["dit"] == "validé:Grace « é » \"q\" \\ \n fin" and "dialog" not in i.etat(0)
    assert i.repond(3, 0) == (200, refus)


def test_boites_de_dialogue(lance):
    verifie_dialogues(lance)


def verifie_saisie_annulee(lance):
    i = lance("--dialogues", "--tours=5", env=VITE)
    assert i.repond(i.boite()["id"], 0)[1] == {"ok": True}
    assert i.repond(i.boite()["id"], 0)[1] == {"ok": True}
    i.attend(lambda p: p.valeurs["dit"] == "oui")
    assert i.repond(i.boite()["id"], 1, "ignoré")[1] == {"ok": True}                # « Annuler » : le texte de départ
    i.attend(lambda p: p.fini)
    assert i.valeurs["dit"] == "annulé:Ada"


def test_saisie_annulee(lance):
    verifie_saisie_annulee(lance)
    i = lance("--dialogues", "--tours=5", env=VITE)
    assert i.repond(i.boite()["id"], 0)[1] == {"ok": True}
    assert i.repond(i.boite()["id"], 0)[1] == {"ok": True}
    assert i.repond(i.boite()["id"], -1)[1] == {"ok": True}                         # refermée sans réponse (Échap)
    i.attend(lambda p: p.fini)
    assert i.valeurs["dit"] == "annulé:Ada"


def verifie_console(lance):
    """Un programme à IHM n'a pas de console : ses demandes de saisie se posent dans sa fenêtre."""
    i = lance("--console", "--tours=5", env=VITE)
    d = i.boite()
    assert d == {"id": 1, "kind": "input", "title": "", "text": "Nom : ", "buttons": ["Valider"], "value": "", "check": "", "cancel": False}
    assert i.repond(1, 0, "Ada Lovelace") == (200, {"ok": True})
    d = i.boite()
    assert (d["id"], d["kind"], d["text"], d["check"], d["buttons"]) == (2, "input", "Gain : ", "f64", ["Valider"]) and i.valeurs["dit"] == "texte:Ada Lovelace"
    assert i.repond(2, 0, "beaucoup") == (200, {"ok": True})                        # pas un nombre : redemandé
    d = i.boite()
    assert (d["id"], d["text"], d["check"]) == (3, "Gain : ", "f64") and i.valeurs["dit"] == "texte:Ada Lovelace"
    assert i.repond(3, 0, " 2,5 ") == (200, {"ok": True})
    d = i.boite()
    assert (d["id"], d["text"], d["check"]) == (4, "Voies : ", "i32") and i.valeurs["dit"] == "nombre:2.5"
    assert i.repond(4, 0, "2.5") == (200, {"ok": True})                             # pas un entier : redemandé
    assert i.repond(i.boite()["id"], 0, "0x10") == (200, {"ok": True})
    d = i.boite()
    assert (d["kind"], d["text"], d["buttons"], d["cancel"]) == ("question", "Prêt ? ", ["Oui", "Non"], False) and i.valeurs["dit"] == "entier:16"
    assert i.repond(d["id"], 1) == (200, {"ok": True})
    d = i.boite()
    assert (d["kind"], d["text"], d["buttons"]) == ("message", "Appuyez sur Entrée… ", ["Continuer"]) and i.valeurs["dit"] == "bool:non"
    assert i.repond(d["id"], 0) == (200, {"ok": True})
    i.attend(lambda p: p.fini)
    assert i.valeurs["dit"] == "entrée" and i.code == 0


def test_demandes_de_la_console_dans_la_fenetre(lance):
    verifie_console(lance)


def verifie_dialogue_fenetre_fermee(lance):
    i = lance("--dialogues", env=VITE)
    i.boite()
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 0 and i.sorties == ["banc : départ"]    # la fenêtre fermée arrête le programme, boîte ouverte ou non


def test_fenetre_fermee_devant_une_boite(lance):
    verifie_dialogue_fenetre_fermee(lance)


def verifie_dialogue_et_arret(lance):
    i = lance("--dialogues", "--arret", "--code=5", env={**VITE, "FILAIRE_IHM_STOP_MS": "3000"})
    i.boite()
    assert i.au_revoir() == (200, {"ok": True})
    # Avec une commande d'arrêt, le diagramme finit de lui-même : ses boîtes se referment sans réponse, les suivantes aussi.
    assert i.sortie() == 5
    assert i.sorties == ["banc : départ", "banc : arrêt demandé", "banc : fin"]


def test_fenetre_fermee_devant_une_boite_avec_arret(lance):
    verifie_dialogue_et_arret(lance)


def verifie_sans_boite(lance):
    """Une page qui ne sait pas montrer les boîtes : elles passent par la console, comme dans tout autre programme."""
    i = lance("--dialogues", "--tours=3", dialogs=False, env=VITE)
    i.attend(lambda p: p.fini)
    # Le message s'écrit ; la question se pose, et n'a pas de réponse : l'entrée du banc est vide.
    assert i.sorties[:2] == ["banc : départ", "Banc : Bonjour.\nLe banc commence.".split("\n")[0]] and "Le banc commence." in i.sorties
    assert any(ligne.startswith("Banc : Continuer ? (o/n) ") for ligne in i.sorties)
    assert i.dernier["error"].startswith("Erreur -2 : plus rien à lire au clavier") and i.code == 1 and "dialog" not in i.dernier
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 1


def test_sans_page_qui_montre_les_boites(lance):
    verifie_sans_boite(lance)


# ----------------------------------------------------------------------------------------------------------------------
# Le navigateur
# ----------------------------------------------------------------------------------------------------------------------

FAUX_NAVIGATEUR = """#!/bin/sh
# Un faux navigateur : il note ses arguments, un par ligne, puis dure le temps qu'on lui dit.
for a in "$@"; do printf '%s\\n' "$a"; done > "$FAUX_ARGS.tmp"
echo $$ > "$FAUX_ARGS.pid"
mv "$FAUX_ARGS.tmp" "$FAUX_ARGS"
[ "$FAUX_DUREE" = "0" ] && exit 0
exec sleep "${FAUX_DUREE:-3600}"
"""


def faux_navigateur(d, nom="faux navigateur"):
    chemin = os.path.join(str(d), nom)
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(FAUX_NAVIGATEUR)
    os.chmod(chemin, os.stat(chemin).st_mode | stat.S_IXUSR)
    return chemin


def arguments(d, delai=20):
    """Ce que le faux navigateur a reçu."""
    chemin = os.path.join(str(d), "args")
    limite = time.time() + delai
    while time.time() < limite:
        if os.path.exists(chemin):
            with open(chemin, encoding="utf-8") as f:
                return f.read().split("\n")[:-1]
        time.sleep(0.01)
    raise AssertionError("le navigateur n'a pas été lancé")


def pid_du_navigateur(d):
    with open(os.path.join(str(d), "args.pid"), encoding="utf-8") as f:
        return int(f.read())


def vivant(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    # Arrêté, il reste un instant dans la table des processus, le temps que son parent le relève.
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


@pytest.fixture(autouse=True)
def menage(tmp_path):
    """Un faux navigateur qui dure encore à la fin de l'essai est arrêté."""
    yield
    try:
        os.kill(pid_du_navigateur(tmp_path), 9)
    except (OSError, ValueError):
        pass


def env_navigateur(d, duree="3600", **plus):
    profil = os.path.join(str(d), "profil d'essai", "Banc")
    return {"FILAIRE_IHM_BROWSER": faux_navigateur(d), "FILAIRE_IHM_PROFILE": profil, "FAUX_ARGS": os.path.join(str(d), "args"), "FAUX_DUREE": duree, **plus}


@posix
def verifie_navigateur(lance, d):
    env = env_navigateur(d, FILAIRE_IHM_FLAGS="  --un-de-plus   --deux=2 ", **VITE)
    i = lance("--tours=100000", env=env, bonjour=False, adresse=False)
    args = arguments(d)
    i.adresse(args[0][len("--app="):])
    assert args[0].startswith("--app=http://127.0.0.1:")
    assert args[1:] == ["--user-data-dir=" + env["FILAIRE_IHM_PROFILE"], "--no-first-run", "--no-default-browser-check", "--disable-sync",
                        "--hide-crash-restore-bubble", "--disable-popup-blocking", "--window-size=336,239", "--un-de-plus", "--deux=2"]
    # Son profil : un dossier à lui, créé avec son témoin de premier lancement.
    assert os.path.isfile(os.path.join(env["FILAIRE_IHM_PROFILE"], "First Run"))
    assert i.erreurs == []                                       # l'adresse n'est dite qu'à la fenêtre
    assert i.bonjour() == (200, {"ok": True})
    i.attend(lambda p: p.valeurs.get("tours", 0) > 3)


@posix
def test_le_navigateur_est_lance(lance, tmp_path):
    verifie_navigateur(lance, tmp_path)


FIXES_NAVIGATEUR = ["--no-first-run", "--no-default-browser-check", "--disable-sync", "--hide-crash-restore-bubble", "--disable-popup-blocking"]


@posix
def verifie_fenetre_agrandie(lance, d):
    """0.62. La fenêtre s'ouvre agrandie : le navigateur le sait (--start-maximized), et ne reçoit plus de taille."""
    env = env_navigateur(d, **VITE)
    i = lance("--tours=100000", "--agrandie", env=env, bonjour=False, adresse=False)
    args = arguments(d)
    assert args[0].startswith("--app=http://127.0.0.1:")
    i.adresse(args[0][len("--app="):])
    assert args[1:] == ["--user-data-dir=" + env["FILAIRE_IHM_PROFILE"], *FIXES_NAVIGATEUR, "--start-maximized"]
    assert i.bonjour() == (200, {"ok": True})
    i.attend(lambda p: p.valeurs.get("tours", 0) > 3)


@posix
def test_la_fenetre_s_ouvre_agrandie(lance, tmp_path):
    verifie_fenetre_agrandie(lance, tmp_path)


@posix
def verifie_agrandie_seule(lance, d):
    """Agrandie, et sa page en ouvre d'autres : le navigateur n'en sait rien, il les agrandirait aussi. Il la lance à sa taille."""
    env = env_navigateur(d, **VITE)
    i = lance("--tours=100000", "--agrandie", "--autres", env=env, bonjour=False, adresse=False)
    args = arguments(d)
    i.adresse(args[0][len("--app="):])
    assert args[1:-1] == ["--user-data-dir=" + env["FILAIRE_IHM_PROFILE"], *FIXES_NAVIGATEUR] and re.fullmatch(r"--window-size=\d+,\d+", args[-1]), args
    assert i.bonjour() == (200, {"ok": True})


@posix
def test_la_fenetre_s_ouvre_agrandie_seule(lance, tmp_path):
    verifie_agrandie_seule(lance, tmp_path)


@posix
def verifie_plein_ecran(lance, d):
    """0.62. La fenêtre s'ouvre en plein écran : le mode kiosque du navigateur, sans taille."""
    env = env_navigateur(d, **VITE)
    i = lance("--tours=100000", "--plein", env=env, bonjour=False, adresse=False)
    args = arguments(d)
    assert args[0] == "--kiosk" and args[1].startswith("--app=http://127.0.0.1:")
    i.adresse(args[1][len("--app="):])
    assert args[2:] == ["--user-data-dir=" + env["FILAIRE_IHM_PROFILE"], *FIXES_NAVIGATEUR]
    assert i.bonjour() == (200, {"ok": True})
    i.attend(lambda p: p.valeurs.get("tours", 0) > 3)


@posix
def test_la_fenetre_s_ouvre_en_plein_ecran(lance, tmp_path):
    verifie_plein_ecran(lance, tmp_path)


@posix
def test_edge_en_plein_ecran(lance, tmp_path):
    """Edge se fait dire le plein écran à sa façon : l'adresse suit --kiosk, puis le genre de son kiosque."""
    env = env_navigateur(tmp_path, **VITE)
    env["FILAIRE_IHM_BROWSER"] = faux_navigateur(tmp_path, nom="msedge")
    i = lance("--tours=100000", "--plein", env=env, bonjour=False, adresse=False)
    args = arguments(tmp_path)
    assert args[0] == "--kiosk" and args[1].startswith("http://127.0.0.1:") and args[2] == "--edge-kiosk-type=fullscreen"
    i.adresse(args[1])
    assert args[3:] == ["--user-data-dir=" + env["FILAIRE_IHM_PROFILE"], *FIXES_NAVIGATEUR]
    assert i.bonjour() == (200, {"ok": True})
    i.attend(lambda p: p.valeurs.get("tours", 0) > 3)


@posix
def verifie_navigateur_parti(lance, d):
    env = env_navigateur(d, duree="1", FILAIRE_IHM_HANDOFF_MS="200", **VITE)
    i = lance(env=env, bonjour=False, adresse=False)
    i.adresse(arguments(d)[0][len("--app="):])
    assert i.bonjour() == (200, {"ok": True})
    i.attend(lambda p: p.valeurs.get("tours", 0) > 3)
    # Le navigateur s'arrête au bout d'une seconde, sans que la page ait dit au revoir, et elle ne dit plus rien.
    assert i.sortie() == 0
    assert i.sorties == ["banc : départ"]


@posix
def test_le_navigateur_s_arrete(lance, tmp_path):
    verifie_navigateur_parti(lance, tmp_path)


@posix
def verifie_passe_la_main(lance, d):
    """Un navigateur déjà ouvert sur ce profil reçoit l'adresse : celui qu'on a lancé se retire aussitôt, et ce n'est pas
    une fenêtre fermée. Ce qui le dit : la page, que l'autre montre, parle encore bien après. Elle peut ensuite se taire
    (une fenêtre réduite dort) : le programme tourne."""
    env = env_navigateur(d, duree="0.5", **{**VITE, "FILAIRE_IHM_GONE_MS": "600"})
    i = lance(env=env, bonjour=False, adresse=False)
    i.adresse(arguments(d)[0][len("--app="):])
    assert i.bonjour() == (200, {"ok": True})
    # Elle redemande l'état, comme une page qui vit, jusqu'à plus d'une seconde après le retrait du navigateur lancé.
    fin = time.time() + 2.2
    while time.time() < fin:
        i.etat(0)
        time.sleep(0.1)
    assert not vivant(pid_du_navigateur(d))
    assert i.tourne(1.8)                                         # puis elle se tait, plus longtemps que le délai
    assert i.etat(0)["values"]["tours"] > 3
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 0


@posix
def test_le_navigateur_passe_la_main(lance, tmp_path):
    verifie_passe_la_main(lance, tmp_path)


@posix
def verifie_navigateur_mort_a_peine_lance(lance, d):
    """Le navigateur lancé s'arrête à peine lancé, et sa page ne dit plus rien : ce n'est pas un passage de main (la page
    parlerait encore), il est mort — tué, planté. Le programme le voit et finit, au lieu de rester sans fenêtre."""
    env = env_navigateur(d, duree="0.5", **VITE)
    i = lance(env=env, bonjour=False, adresse=False)
    i.adresse(arguments(d)[0][len("--app="):])
    assert i.bonjour() == (200, {"ok": True})
    i.attend(lambda p: p.valeurs.get("tours", 0) > 3)
    debut = time.time()
    assert i.sortie(6) == 0                                      # plus un mot : le navigateur s'arrête, puis le programme
    assert time.time() - debut < 5 and not vivant(pid_du_navigateur(d))
    assert i.sorties == ["banc : départ"]


@posix
def test_le_navigateur_meurt_a_peine_lance(lance, tmp_path):
    verifie_navigateur_mort_a_peine_lance(lance, tmp_path)


def verifie_page_parle_encore(lance, d):
    """Le navigateur lancé s'est arrêté, mais une page demande toujours l'état (elle vit dans un autre) : le programme tourne."""
    env = env_navigateur(d, duree="1", FILAIRE_IHM_HANDOFF_MS="200", **VITE)
    i = lance(env=env, bonjour=False, adresse=False)
    i.adresse(arguments(d)[0][len("--app="):])
    assert i.bonjour() == (200, {"ok": True})
    limite = time.time() + 3
    while time.time() < limite:
        i.etat(0)
        time.sleep(0.05)
    assert i.tourne(0.1)
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 0


@posix
def test_la_page_parle_encore_apres_le_navigateur(lance, tmp_path):
    verifie_page_parle_encore(lance, tmp_path)


@posix
def verifie_derniere_demande(lance, d):
    """Le navigateur s'arrête d'un coup (on l'a tué) : une demande qu'il venait d'envoyer arrive encore après lui, puis plus
    rien. C'est le silence qui compte : le programme finit, il ne reste pas à attendre une fenêtre qui n'est plus là."""
    env = env_navigateur(d, duree="1", FILAIRE_IHM_HANDOFF_MS="200", **VITE)
    i = lance(env=env, bonjour=False, adresse=False)
    i.adresse(arguments(d)[0][len("--app="):])
    assert i.bonjour() == (200, {"ok": True})
    pid = pid_du_navigateur(d)
    limite = time.time() + 10
    while vivant(pid) and time.time() < limite:
        time.sleep(0.01)
    assert not vivant(pid)
    time.sleep(0.05)
    assert i.etat(0)["done"] is False                # la demande en retard
    debut = time.time()
    assert i.sortie(delai=8) == 0 and time.time() - debut < 4
    assert i.sorties == ["banc : départ"]


@posix
def test_une_demande_arrive_apres_le_navigateur(lance, tmp_path):
    verifie_derniere_demande(lance, tmp_path)


@posix
def test_profil_deja_la(lance, tmp_path):
    """Un profil qui existe déjà garde ce qu'il contient, et ne reçoit pas de témoin de premier lancement."""
    env = env_navigateur(tmp_path, **VITE)
    os.makedirs(env["FILAIRE_IHM_PROFILE"])
    with open(os.path.join(env["FILAIRE_IHM_PROFILE"], "Preferences"), "w", encoding="utf-8") as f:
        f.write("{}")
    i = lance("--tours=3", env=env, bonjour=False, adresse=False)
    arguments(tmp_path)
    assert sorted(os.listdir(env["FILAIRE_IHM_PROFILE"])) == ["Preferences"]
    i.tue()


@posix
def verifie_navigateur_du_systeme(lance, d):
    """Ni Edge ni Chrome : l'adresse va au navigateur par défaut du système."""
    outils = os.path.join(str(d), "outils")
    os.makedirs(outils)
    faux = faux_navigateur(outils, "xdg-open")
    assert os.path.basename(faux) == "xdg-open"
    env = {"FILAIRE_IHM_BROWSER": os.path.join(str(d), "absent"), "PATH": outils + os.pathsep + "/usr/bin" + os.pathsep + "/bin",
           "FAUX_ARGS": os.path.join(str(d), "args"), "FAUX_DUREE": "0", **VITE}
    i = lance("--tours=4", env=env, bonjour=False, adresse=False)
    args = arguments(d)
    assert len(args) == 1 and args[0].startswith("http://127.0.0.1:")
    i.adresse(args[0])
    assert i.bonjour() == (200, {"ok": True})
    i.attend(lambda p: p.fini)
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 0


@posix
def test_navigateur_par_defaut(lance, tmp_path):
    verifie_navigateur_du_systeme(lance, tmp_path)


@posix
def verifie_aucun_navigateur(lance, d):
    vide = os.path.join(str(d), "vide")
    os.makedirs(vide)
    i = lance("--tours=4", env={"FILAIRE_IHM_BROWSER": os.path.join(str(d), "absent"), "PATH": vide}, bonjour=False, adresse=False)
    assert i.sortie() == 3 and i.sorties == ["banc : pas de fenêtre"]
    assert len(i.erreurs) == 1 and i.erreurs[0].startswith("Banc d'IHM : La fenêtre du programme ne s'ouvre pas : aucun navigateur capable d'une fenêtre d'application")
    assert "Installez Microsoft Edge ou Google Chrome" in i.erreurs[0]


@posix
def test_aucun_navigateur(lance, tmp_path):
    verifie_aucun_navigateur(lance, tmp_path)


@posix
def test_navigateur_nomme(lance, tmp_path):
    """FILAIRE_IHM_BROWSER peut être un nom : le système le cherche comme une commande."""
    outils = os.path.join(str(tmp_path), "outils")
    os.makedirs(outils)
    faux_navigateur(outils, "mon-navigateur")
    env = {"FILAIRE_IHM_BROWSER": "mon-navigateur", "PATH": outils + os.pathsep + "/usr/bin" + os.pathsep + "/bin",
           "FILAIRE_IHM_PROFILE": os.path.join(str(tmp_path), "p"), "FAUX_ARGS": os.path.join(str(tmp_path), "args"), "FAUX_DUREE": "3600"}
    i = lance("--tours=3", env=env, bonjour=False, adresse=False)
    assert arguments(tmp_path)[0].startswith("--app=http://127.0.0.1:")
    i.tue()


@posix
def test_fenetre_qui_ne_se_ferme_pas_navigateur_arrete(lance, tmp_path):
    """La fenêtre devait se fermer à la fin ; elle ne l'a pas fait : au bout de trois secondes, le navigateur lancé est arrêté."""
    env = env_navigateur(tmp_path, duree="3600", FILAIRE_IHM_HANDOFF_MS="200", FILAIRE_IHM_GONE_MS="200")
    i = lance("--tours=5", "--ferme", env=env, bonjour=False, adresse=False)
    i.adresse(arguments(tmp_path)[0][len("--app="):])
    assert i.bonjour() == (200, {"ok": True})
    i.attend(lambda p: p.fini)
    debut = time.time()
    assert i.sortie(20) == 0
    assert 2.5 < time.time() - debut < 4.9                       # avant les cinq secondes : c'est l'arrêt du navigateur qui l'a libéré
    assert not vivant(pid_du_navigateur(tmp_path))


@posix
def verifie_plein_ecran_ferme_plus_tot(lance, d):
    """0.62. En plein écran, la fenêtre qui ne se ferme pas d'elle-même à la fin est fermée au bout d'une seconde, et non de
    trois : le mode kiosque d'un navigateur peut refuser à sa page de se fermer, et l'écran n'a pas de croix."""
    env = env_navigateur(d, duree="3600", FILAIRE_IHM_HANDOFF_MS="200", FILAIRE_IHM_GONE_MS="200")
    i = lance("--tours=5", "--ferme", "--plein", env=env, bonjour=False, adresse=False)
    i.adresse(arguments(d)[1][len("--app="):])
    assert i.bonjour() == (200, {"ok": True})
    i.attend(lambda p: p.fini)
    debut = time.time()
    assert i.sortie(20) == 0
    assert 0.7 < time.time() - debut < 2.4
    assert not vivant(pid_du_navigateur(d))


@posix
def test_plein_ecran_ferme_plus_tot_a_la_fin(lance, tmp_path):
    verifie_plein_ecran_ferme_plus_tot(lance, tmp_path)


def verifie_fermee_a_la_fin_sans_au_revoir(lance, d):
    """Réglée pour se fermer à la fin, la fenêtre se ferme, et son navigateur s'arrête avec elle : l'au revoir de la page ne
    part pas toujours. Le navigateur lancé arrêté après la fin du diagramme, c'est la fenêtre fermée : le programme finit
    aussitôt, sans attendre les trois secondes au bout desquelles il l'arrêterait, ni les cinq de sûreté. (Délais d'office :
    ce navigateur, arrêté dans ses cinq premières secondes, pourrait avoir passé la main ; après la fin, peu importe.)"""
    env = env_navigateur(d, duree="3600")
    i = lance("--tours=5", "--ferme", env=env, bonjour=False, adresse=False)
    i.adresse(arguments(d)[0][len("--app="):])
    assert i.bonjour() == (200, {"ok": True})
    i.attend(lambda p: p.fini)
    assert i.dernier["closing"] is True
    debut = time.time()
    os.kill(pid_du_navigateur(d), signal.SIGTERM)                # la fenêtre s'est fermée, son navigateur avec elle ; pas d'au revoir
    assert i.sortie(8) == 0 and time.time() - debut < 2


@posix
def test_fenetre_fermee_a_la_fin_sans_au_revoir(lance, tmp_path):
    verifie_fermee_a_la_fin_sans_au_revoir(lance, tmp_path)


# ----------------------------------------------------------------------------------------------------------------------
# Sous ASan et UBSan, puis des fautes posées dans la source
# ----------------------------------------------------------------------------------------------------------------------

VERIFICATIONS = [verifie_fichiers, verifie_jeton_et_hote, verifie_attend_la_page, verifie_pas_de_page, verifie_valeurs, verifie_trace, verifie_naissances,
                 verifie_fermeture,
                 verifie_rechargement, verifie_page_qui_reparle, verifie_retardataire, verifie_au_revoir_retardataire, verifie_au_revoir_avant_bonjour,
                 verifie_deux_pages, verifie_arret_demande, verifie_arret_trop_long, verifie_fin,
                 verifie_ferme_a_la_fin, verifie_erreur, verifie_dialogues, verifie_saisie_annulee, verifie_console, verifie_dialogue_fenetre_fermee,
                 verifie_dialogue_et_arret, verifie_sans_boite]


@pytest.mark.parametrize("verification", VERIFICATIONS, ids=lambda v: v.__name__[len("verifie_"):])
def test_sous_asan(banc_asan, lance, verification):
    lances = []

    def lanceur(*args, **k):
        lances.append(lance(*args, exe=banc_asan, **k))
        return lances[-1]

    verification(lanceur)
    for i in lances:
        i.tue()
        rapport = "\n".join(i.erreurs)
        assert "ERROR: AddressSanitizer" not in rapport and "runtime error" not in rapport and "LeakSanitizer" not in rapport, rapport[-3000:]


# Chaque faute : le texte de la source à changer (présent une seule fois), ce qui le remplace, la vérification qui doit la voir.
FAUTES = [
    ("la fermeture suit un long fichier de trop près", "link::finishOnceRead(stream, out.size());", "stream.finish();", verifie_long_fichier),
    ("pas de délai de grâce", "if (r.pages.empty() && (r.closing || now - r.emptySince >= r.graceMs)) return true;",
     "if (r.pages.empty()) return true;", verifie_rechargement),
    ("le délai de grâce ne part pas du départ de la page", "if (r.pages.erase(page) > 0 && r.pages.empty()) r.emptySince = nowMs();",
     "if (r.pages.erase(page) > 1 && r.pages.empty()) r.emptySince = nowMs();", verifie_fermeture),
    ("au revoir de la première page suffit", "if (r.pages.erase(page) > 0 && r.pages.empty()) r.emptySince = nowMs();",
     "r.pages.clear(); r.emptySince = nowMs();", verifie_deux_pages),
    ("une page qui reparle n'est pas comptée", "heard(r, page.size() <= 64 ? page : std::string(), rank);",
     "heard(r, std::string(), rank);", verifie_page_qui_reparle),
    ("une demande retardataire ramène la page", "    if (rank < known.last) return false;\n", "", verifie_retardataire),
    ("l'au revoir ne regarde pas son rang", "    if (!counts(r, page, rank)) return \"{\\\"ok\\\":true}\";\n", "", verifie_au_revoir_retardataire),
    ("l'au revoir d'une page pas encore vue ne dit rien", "        r.seen = true;\n        if (r.pages.empty()) r.emptySince = nowMs();\n", "", verifie_au_revoir_avant_bonjour),
    ("le diagramme n'attend pas la page", "            if (r.seen) break;\n", "            break;\n", verifie_attend_la_page),
    ("la page absente n'arrête rien", "        if (Clock::now() >= until) {\n            fl::ihm::alert(app, \"La fenêtre du programme s'est ouverte",
     "        if (false) {\n            fl::ihm::alert(app, \"La fenêtre du programme s'est ouverte", verifie_pas_de_page),
    ("les fichiers demandent le jeton", "        if (r.ihm && !api) {\n            if (req.method == \"GET\") serveAsset(*stream, req.path);",
     "        if (r.ihm && !api && req.query[\"t\"] == r.token) {\n            if (req.method == \"GET\") serveAsset(*stream, req.path);", verifie_fichiers),
    ("bonjour sans jeton", "        if (r.token.empty() || req.query[\"t\"] != r.token) {\n            respond(*stream, 403, failure(\"jeton refusé\"));",
     "        if (r.ihm && req.path != \"/hello\" && (r.token.empty() || req.query[\"t\"] != r.token)) {\n            respond(*stream, 403, failure(\"jeton refusé\"));", verifie_jeton_et_hote),
    ("la trace repart quand la page se recharge", "if (const auto known = r.traced.find(m.name); known != r.traced.end() && known->second == capacity) continue;",
     "", verifie_trace),
    ("la commande d'arrêt n'est pas mise à vrai", "pressed = userAssign(*slot, \"true\", false, false, ignored);",
     "pressed = false;", verifie_arret_demande),
    ("le ménage n'a pas de limite", "while (!r.done && Clock::now() < until) std::this_thread::sleep_for(std::chrono::milliseconds(10));\n    return r.done;",
     "while (!r.done) std::this_thread::sleep_for(std::chrono::milliseconds(10));\n    return r.done;", verifie_arret_trop_long),
    ("l'état n'attend plus après la fin", "while (r.version.load() <= since && (!r.done || r.ihm) && !r.stopping && Clock::now() < until)",
     "while (r.version.load() <= since && !r.done && !r.stopping && Clock::now() < until)", verifie_fin),
    ("le programme finit sans attendre la fenêtre", "    while (!r.windowGone) {\n        std::this_thread::sleep_for(std::chrono::milliseconds(10));\n        if (!r.closing) continue;",
     "    while (false) {\n        std::this_thread::sleep_for(std::chrono::milliseconds(10));\n        if (!r.closing) continue;", verifie_fin),
    ("la fenêtre se ferme sur une erreur", "if (r.closeAtEnd && error.empty()) r.closing = true;", "if (r.closeAtEnd) r.closing = true;", verifie_erreur),
    ("la fenêtre ne se ferme pas à la fin", "if (r.closeAtEnd && error.empty()) r.closing = true;", "", verifie_ferme_a_la_fin),
    ("l'erreur n'est pas dite", "if (!r.error.empty()) more += \",\\\"error\\\":\" + quoted(r.error);", "", verifie_erreur),
    ("une réponse à une autre boîte est prise", "if (!r.dialogOpen || r.answered || std::strtoull(id->c_str(), nullptr, 10) != r.dialogId) return failure(\"cette boîte n'attend plus de réponse\");",
     "if (!r.dialogOpen || r.answered) return failure(\"cette boîte n'attend plus de réponse\");", verifie_dialogues),
    ("le texte saisi est perdu", "if (const std::string* text = memberOf(members, \"text\")) stringOf(*text, r.answer.text);", "", verifie_dialogues),
    ("une boîte ouverte retient le programme", "            if (r.answered || r.windowGone || r.stopping || late) {\n                if (r.answered) answer = r.answer;",
     "            if (r.answered || r.stopping || late) {\n                if (r.answered) answer = r.answer;", verifie_dialogue_et_arret),
    ("les boîtes s'ouvrent sans page qui les montre", "    return r.dialogs && r.port.load() != 0 && !r.finished;", "    return r.port.load() != 0 && !r.finished;", verifie_sans_boite),
    ("un navigateur qui passe la main compte pour une fenêtre fermée",
     "    if (lifetime < r.handoffMs) {\n        r.browserEarly = true;\n        r.browserEarlyAt = now;\n        return;\n    }\n", "", verifie_passe_la_main),
    ("une page qui parle après le retrait du navigateur ne confirme rien", "    if (r.browserEarly && now > r.browserEarlyAt + kHandoffTalkMs) r.handedOff = true;\n", "", verifie_passe_la_main),
    ("à la fin, le navigateur arrêté ne dit rien de la fenêtre", "    if (r.closing && r.browserExitAt != 0 && r.browserExitAt >= r.endedAt) return true;\n", "",
     verifie_fermee_a_la_fin_sans_au_revoir),
    ("un navigateur mort à peine lancé retient le programme", "    return r.browserEarly && !r.handedOff && now - (std::max)(r.browserEarlyAt, r.lastHeard) >= r.goneMs;",
     "    return false;", verifie_navigateur_mort_a_peine_lance),
    ("l'arrêt du navigateur ne compte pas", "    r.browserGone = true;\n", "", verifie_navigateur_parti),
    ("une demande arrivée après le navigateur retient le programme", "    if (r.browserGone && now - (std::max)(r.browserGoneAt, r.lastHeard) >= r.goneMs) return true;",
     "    if (r.browserGone && r.lastHeard <= r.browserGoneAt && now - r.browserGoneAt >= r.goneMs) return true;", verifie_derniere_demande),
    ("une page qui parle encore ne retient pas le programme", "    if (r.browserGone && now - (std::max)(r.browserGoneAt, r.lastHeard) >= r.goneMs) return true;",
     "    if (r.browserGone && now - r.browserGoneAt >= r.goneMs) return true;", verifie_page_parle_encore),
    ("le navigateur n'est pas lancé à la taille de la fenêtre", "window.width = ihm.width > 0 && ihm.height > 0 ? ihm.width + kFrameWidth : 0;",
     "window.width = 0;", verifie_navigateur),
    ("la fenêtre agrandie est lancée à sa taille", "ihm.start == 1 ? fl::ihm::Start::Maximized : fl::ihm::Start::Sized;",
     "fl::ihm::Start::Sized;", verifie_fenetre_agrandie),
    ("les autres fenêtres s'ouvrent agrandies", "        window.others = ihm.others;\n", "", verifie_agrandie_seule),
    ("le plein écran est lancé agrandi", "window.start = ihm.start == 2 ? fl::ihm::Start::Fullscreen :", "window.start = ihm.start == 2 ? fl::ihm::Start::Maximized :",
     verifie_plein_ecran),
    ("en plein écran, la fenêtre n'est pas fermée plus tôt", "if (waited > (r.fullscreen ? 1000 : 3000) && !forced) {", "if (waited > 3000 && !forced) {",
     verifie_plein_ecran_ferme_plus_tot),
]


@pytest.mark.parametrize("nom,ancre,remplace,verification", FAUTES, ids=[f[0] for f in FAUTES])
def test_les_essais_voient_les_fautes(tmp_path, lance, nom, ancre, remplace, verification):
    with open(TRANSPORT, encoding="utf-8") as f:
        source = f.read()
    assert source.count(ancre) == 1, (nom, source.count(ancre))
    fautif = tmp_path / "panel_transport.cpp"
    fautif.write_text(source.replace(ancre, remplace), encoding="utf-8")
    mutant = compile_(tmp_path, "mutant", "-O0", transport=str(fautif), includes=(RESOURCES,))
    lances = []

    def lanceur(*args, **k):
        lances.append(lance(*args, exe=mutant, **k))
        return lances[-1]

    # Une vérification qui attendait une exception et n'en a pas reçu échoue par pytest.fail : c'est aussi avoir vu la faute.
    with pytest.raises((AssertionError, OSError, ValueError, KeyError, pytest.fail.Exception)):
        if verification.__code__.co_argcount == 2:
            verification(lanceur, tmp_path)
        else:
            verification(lanceur)


def test_les_essais_voient_une_version_prise_avant_l_inscription(tmp_path, lance):
    """La même preuve pour fl_panel.h : une variable y prend de nouveau sa version avant de s'inscrire, comme jusqu'à la
    0.62, et l'essai des naissances le voit. La faute ne se montre que si la demande d'état repasse devant la commande
    qui attend le verrou ; il suffit que cela arrive à l'une des six naissances."""
    with open(PANNEAU, encoding="utf-8") as f:
        source = f.read()
    ancre = ("        fl::panel::add(*this);   // la valeur de départ que donne l'exécution, s'il y en a une, la remplace\n"
             "        const std::lock_guard<std::mutex> lock(mu_);\n"
             "        changed_ = fl::panel::nextVersion();\n")
    assert source.count(ancre) == 1, source.count(ancre)
    d = tmp_path / "src"
    d.mkdir()
    (d / "fl_panel.h").write_text(source.replace(ancre, "        changed_ = fl::panel::nextVersion();\n        fl::panel::add(*this);\n"), encoding="utf-8")
    # Le dossier du mutant passe avant celui des ressources : c'est son fl_panel.h que le banc prend.
    mutant = compile_(tmp_path, "mutant", "-O0", includes=(str(d), RESOURCES))
    with pytest.raises(AssertionError):
        verifie_naissances(lambda *args, **k: lance(*args, exe=mutant, **k))
