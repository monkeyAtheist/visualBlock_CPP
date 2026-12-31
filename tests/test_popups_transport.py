"""Les popups d'un programme, au plus près (après la 0.62) : ce que resources/fl_dialog.h (PopupBox, notification) et
resources/panel_transport.cpp en font, par le banc tests/banc_popups.cpp, un petit programme écrit à la main. Les essais
jouent la page.

Ce que la page lit de chaque sorte de popup, et ce que le programme retient de la réponse : le bouton, les cases, la réponse
choisie, le texte, le nombre ; une réponse mal faite ne lui en fait pas dire plus ; une popup qui se referme seule, que la
page réponde ou se taise ; son image ; la fenêtre fermée devant elle ; les notifications, leur temps, leur nombre ; la
console, quand il n'y a pas de fenêtre. Puis des fautes posées dans les sources, que ces essais doivent voir, et le tout
sous ASan et UBSan.

    python3 -m pytest tests/test_popups_transport.py
"""
import os
import struct
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from harness import ROOT
from test_ihm_transport import ASAN, FENETRE, LIAISON, RESOURCES, TRANSPORT, VITE, WARNINGS, Ihm

BANC = os.path.join(ROOT, "tests", "banc_popups.cpp")
BOITES = os.path.join(RESOURCES, "fl_dialog.h")
OUI = (200, {"ok": True})
POINTS = ["Le capot est fermé", "L'alimentation est branchée", "Personne n'est à portée"]
CYCLES = ["Court", "Normal", "Long"]


def objet(d, source, *flags, avant=()):
    """Compile une source à part : une faute n'en touche qu'une, les autres objets servent à toutes."""
    sortie = os.path.join(str(d), os.path.basename(source) + ".o")
    inc = [x for i in (*avant, RESOURCES) for x in ("-I", i)]
    r = subprocess.run(["g++", "-std=c++17", *flags, *inc, "-c", "-o", sortie, source], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:4000]
    return sortie


def lie(d, objets, *flags):
    exe = os.path.join(str(d), "banc_popups")
    r = subprocess.run(["g++", *flags, "-o", exe, *objets, "-pthread"], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


def tous(d, *flags):
    sources = (BANC, TRANSPORT, LIAISON, FENETRE)
    with ThreadPoolExecutor(len(sources)) as ensemble:
        return dict(zip(sources, ensemble.map(lambda s: objet(d, s, *flags), sources)))


@pytest.fixture(scope="module")
def objets(tmp_path_factory):
    return tous(tmp_path_factory.mktemp("popups"), "-O1", *WARNINGS)


@pytest.fixture(scope="module")
def banc(objets, tmp_path_factory):
    return lie(tmp_path_factory.mktemp("popups_exe"), objets.values())


@pytest.fixture
def lance(banc):
    """Lance le banc sur ces scènes ; ce qui tourne encore à la fin de l'essai est arrêté."""
    lances = []

    def lanceur(*scenes, exe=None, **k):
        k.setdefault("env", VITE)
        lances.append(Ihm(exe or banc, *scenes, **k))
        lances[-1].exe = exe or banc
        return lances[-1]

    lanceur.banc = banc
    yield lanceur
    for i in lances:
        i.tue()


def popup(ident, kind="popup", title="Banc", text="Un texte.", buttons=("OK",), value="", check="", cancel=False, **plus):
    """Ce que la page lit d'une popup : ce que toutes disent, et ce que celle-ci dit en plus."""
    return {"id": ident, "kind": kind, "title": title, "text": text, "buttons": list(buttons), "value": value, "check": check, "cancel": cancel, **plus}


def repond(i, bouton, **plus):
    """Répond à la popup ouverte, comme sa page : son bouton, et ce qu'on y a laissé."""
    d = i.boite()
    assert i.demande("POST", f"/answer?t={i.jeton}", {"id": d["id"], "button": bouton, "text": "", **plus}) == OUI
    return d


def ligne(i, debut, delai=10):
    """La ligne où le banc dit ce que cette scène a rendu."""
    limite = time.time() + delai
    while time.time() < limite:
        for une in list(i.sorties):
            if une.startswith(debut + " : "):
                return une[len(debut) + 3:]
        time.sleep(0.005)
    raise AssertionError((debut, i.sorties, i.erreurs))


# --- ce que la page lit, ce que le programme retient ----------------------------------------------------------------------

def verifie_boutons(lance):
    """Une popup, ses boutons : ce que la page en lit, et ce que « bouton » et « validé ? » disent de chacun."""
    i = lance("simple", "neutre", "riche", "sans bouton", "noms vides", "simple")
    assert i.boite() == popup(1, text='Bonjour "é" \\\nligne 2')           # neutre : ni nature, ni largeur, ni rien d'office
    time.sleep(0.1)
    assert i.sorties == [] and i.etat(0)["dialog"]["id"] == 1               # le programme attend
    repond(i, 0)
    assert ligne(i, "simple") == "validé, bouton 1"
    assert repond(i, 0) == popup(2)
    d = repond(i, 1)
    left = d.pop("left")
    assert d == popup(3, nature="warning", buttons=["Oui", "Non", "Plus tard"], cancel=True, width=640, late=1, picture={"id": "popup-3", "w": 4, "h": 2})
    assert 58000 < left <= 60000 and ligne(i, "riche") == "non validé, bouton 0"
    assert repond(i, -1) == popup(4, nature="info", buttons=[], cancel=True)            # sans bouton ni délai : sa croix, toujours
    assert ligne(i, "sans bouton") == "non validé, bouton -1"
    assert repond(i, 2) == popup(5, buttons=["OK", "Annuler", "Autre"])                 # trois au plus ; un nom vide a le sien
    assert ligne(i, "noms vides") == "non validé, bouton 2"
    repond(i, 7)                                                                         # un bouton qu'elle n'a pas
    i.attend(lambda p: p.fini)
    assert i.sorties[-2:] == ["simple : non validé, bouton -1", "fin"]


def test_ses_boutons(lance):
    verifie_boutons(lance)


def verifie_cases(lance):
    """Des cases à cocher : « cochées » est ce qu'on y a laissé après A et C, ce qu'il y avait au départ après B."""
    i = lance(*["cocher"] * 5, "une case", "aucune case")
    cases = popup(1, "check", "Points", buttons=["Continuer", "Annuler"], items=POINTS, on="100", need=2)
    assert repond(i, 0, on="111") == cases
    assert ligne(i, "cocher") == "validé, bouton 1, cases 111, toutes"
    for marques, rendu in (("1", "100"), ("0101111", "010"), ("é\"x", "000")):            # une réponse mal faite
        repond(i, 0, on=marques)
        i.attend(lambda p: len(p.sorties) > 1 and "dialog" in p.dernier)
        assert i.sorties.pop() == f"cocher : validé, bouton 1, cases {rendu}", marques
    repond(i, 1, on="111")
    d = repond(i, 2, on="001")
    assert i.sorties[1] == "cocher : non validé, bouton 0, cases 100"
    assert d == popup(6, "check", "Points", buttons=["Continuer", "Annuler", "Tout refaire"], items=POINTS, on="010", need=1)
    assert ligne(i, "une case") == "non validé, bouton 2, cases 001"
    assert repond(i, 0) == popup(7, "check", "Points", buttons=["Continuer", "Annuler"])   # rien à cocher : rien à attendre
    assert ligne(i, "aucune case") == "validé, bouton 1, cases , toutes"


def test_ses_cases(lance):
    verifie_cases(lance)


def verifie_choix(lance):
    """Une réponse parmi plusieurs : son rang et son texte ; après B, ou sans réponse, le choix du départ."""
    i = lance("choisir", "choisir", "choisir", "choisir", "menu", "menu", "directs", "aucun choix")
    d = popup(1, "choose", "Cycle", buttons=["Valider", "Annuler"], items=CYCLES, pick=1, look="list")
    assert repond(i, 0, pick=2) == d
    assert ligne(i, "choisir") == "validé, bouton 1, rang 2, « Long »"
    for bouton, pick, rendu in ((1, 2, "non validé, bouton 0, rang 1, « Normal »"), (-1, 0, "non validé, bouton -1, rang 1, « Normal »"), (0, 3, "validé, bouton 1, rang -1, «  »")):
        repond(i, bouton, pick=pick)
        i.attend(lambda p: len(p.sorties) > 1 and "dialog" in p.dernier)
        assert i.sorties.pop() == "choisir : " + rendu
    # Un choix de départ que la popup n'a pas : aucun.
    assert repond(i, 2, pick=0) == popup(5, "choose", "Cycle", buttons=["Valider", "Annuler", "Autre"], items=CYCLES, look="menu", need=1)
    assert ligne(i, "menu") == "non validé, bouton 2, rang 0, « Court »"
    repond(i, 1, pick=0)
    assert repond(i, 0, pick=1) == popup(7, "choose", "Cycle", buttons=["OK", "Annuler"], items=CYCLES, look="buttons")
    assert i.sorties[2] == "menu : non validé, bouton 0, rang -1, «  »" and ligne(i, "directs") == "validé, bouton 1, rang 1, « Normal »"
    # Sans réponse à proposer, ses boutons servent : elle n'en attend aucune.
    assert repond(i, 0, pick=0) == popup(8, "choose", "Cycle", buttons=["Valider", "Annuler"], look="list")
    assert ligne(i, "aucun choix") == "validé, bouton 1, rang -1, «  »"


def test_ses_reponses(lance):
    verifie_choix(lance)


def verifie_saisies(lance):
    """Un texte, un mot de passe, plusieurs lignes ; un nombre, ses bornes, un entier, un curseur."""
    i = lance("saisir", "saisir", "secret", "lignes", "nombre", "nombre", "nombre", "nombre", "à l'envers", "entier", "entier", "curseur", "curseur", "curseur ouvert")
    assert repond(i, 0, text='Zoé "\\\n') == popup(1, "prompt", "Nom", buttons=["Valider", "Annuler"], value="Ada", look="line", need=1, hint="Prénom", most=8)
    i.attend(lambda p: p.dernier.get("dialog", {}).get("id") == 2)
    assert i.sorties == ['saisir : validé, bouton 1, « Zoé "\\', " »"]
    repond(i, 1, text="Zoé")
    assert repond(i, 0, text="0000") == popup(3, "prompt", "Code", buttons=["Valider"], value="1234", look="secret")
    assert i.sorties[2] == "saisir : non validé, bouton 0, « Ada »" and ligne(i, "secret") == "validé, bouton 1, « 0000 »"
    assert repond(i, -1, text="autre") == popup(4, "prompt", "Notes", buttons=["Valider"], value="une\ndeux", look="lines")
    d = popup(5, "number", "Tension", buttons=["Valider", "Annuler"], value="2.5", check="f64", look="field", hint="V", low=-1, high=12)
    assert repond(i, 0, text=" 3,5 ") == d and i.sorties[4:6] == ["lignes : non validé, bouton -1, « une", "deux »"]
    # La page refuse un nombre hors des bornes, ou ce qui n'en est pas un ; si elle ne le fait pas, il n'en sort pas.
    for bouton, texte in ((0, "99"), (0, "beaucoup"), (1, "4")):
        repond(i, bouton, text=texte)
    assert repond(i, 0, text="-9") == popup(9, "number", "Tension", buttons=["Valider", "Annuler"], value="2.5", check="f64", look="field", low=-1, high=12)
    assert i.sorties[6:10] == ["nombre : validé, bouton 1, 3.5", "nombre : validé, bouton 1, 12", "nombre : validé, bouton 1, 2.5", "nombre : non validé, bouton 0, 2.5"]
    # D'un entier, le départ est arrondi, et les bornes sont les entiers qu'elles contiennent.
    assert repond(i, 0, text="0x5") == popup(10, "number", "Voies", buttons=["Valider", "Annuler"], value="3", check="i32", look="field", low=1, high=8)
    repond(i, 0, text="3.7")
    assert ligne(i, "à l'envers") == "validé, bouton 1, -1" and ligne(i, "entier") == "validé, bouton 1, 5"
    # Un curseur part d'une valeur qu'il peut montrer ; sans ses deux bornes, un champ.
    d = popup(12, "number", "Consigne", buttons=["Valider", "Annuler"], value="100", check="f64", look="slider", hint="°C", low=0, high=100, step=0.5)
    assert repond(i, 0, text="42.5") == d
    repond(i, 1, text="1")
    assert repond(i, 0, text="1e3") == popup(14, "number", "Consigne", buttons=["Valider", "Annuler"], value="20", check="f64", look="field", low=0)
    i.attend(lambda p: p.fini)
    assert i.sorties[11:] == ["entier : validé, bouton 1, 5", "entier : validé, bouton 1, 3", "curseur : validé, bouton 1, 42.5", "curseur : non validé, bouton 0, 200",
                              "curseur ouvert : validé, bouton 1, 1000", "fin"], i.sorties


def test_ses_saisies(lance):
    verifie_saisies(lance)


def verifie_image(lance):
    """L'image d'une popup, entière ou réduite : ses pixels se demandent à part, tant que la popup est ouverte."""
    i = lance("riche", "simple")
    assert i.boite()["picture"] == {"id": "popup-1", "w": 4, "h": 2}
    code, genre, corps = i.brut("GET", f"/picture?id=popup-1&t={i.jeton}")
    assert (code, genre) == (200, "application/octet-stream") and struct.unpack("<II", corps[:8]) == (4, 2)
    assert corps[8:] == b"\xff\x00\x00\xff" * 4 + b"\x00\x00\xff\xff" * 4
    code, _, corps = i.brut("GET", f"/picture?id=popup-1&k=2&t={i.jeton}")
    assert code == 200 and struct.unpack("<II", corps[:8]) == (2, 1) and len(corps) == 16
    assert i.brut("GET", "/picture?id=popup-1")[0] == 403 and i.brut("GET", f"/picture?id=popup-2&t={i.jeton}")[0] == 404
    repond(i, 0)
    assert i.boite()["id"] == 2 and "picture" not in i.dernier["dialog"]
    assert i.brut("GET", f"/picture?id=popup-1&t={i.jeton}")[0] == 404
    assert struct.unpack("<II", i.brut("GET", f"/picture?id=popup-2&t={i.jeton}")[2][:8]) == (0, 0)      # la seconde n'en a pas


def test_son_image(lance):
    verifie_image(lance)


# --- ce qui la referme sans qu'on y réponde ---------------------------------------------------------------------------------

def verifie_delai(lance):
    """Une popup qui se referme seule dit ce qu'il lui reste. La page répond pour elle à la fin ; si elle se tait — sa fenêtre
    est réduite, et le navigateur l'endort —, le programme n'attend qu'un peu plus, et continue comme par le bouton dit. Le
    premier bouton, quand quelque chose est à remplir, n'est pas supposé : la popup est restée sans réponse."""
    muettes = [lance(s) for s in ("seule A", "seule B", "seule", "seule A à cocher")]
    lus = [i.boite() for i in muettes]
    depart = time.time()
    assert [d.get("late") for d in lus] == [0, 1, None, 0] and all(0 <= d["left"] <= 300 for d in lus), lus
    assert [d["cancel"] for d in lus] == [False] * 4 and lus[2]["buttons"] == []
    time.sleep(0.15)
    assert muettes[0].etat(0)["dialog"]["left"] <= 160
    # Le retard laissé à la page : elle peut encore répondre après la fin du temps.
    tardive = lance("seule A à cocher")
    tardive.boite()
    time.sleep(0.6)
    assert tardive.etat(0).get("dialog", {}).get("left") == 0
    assert tardive.demande("POST", f"/answer?t={tardive.jeton}", {"id": 1, "button": 0, "on": "111"}) == OUI
    assert ligne(tardive, "seule A à cocher") == "validé, bouton 1, cases 111, toutes"
    for i, rendu in zip(muettes, ("seule A : validé, bouton 1", "seule B : non validé, bouton 0, cases 100", "seule : non validé, bouton -1", "seule A à cocher : non validé, bouton -1, cases 000")):
        i.attend(lambda p: p.fini)
        assert i.sorties == [rendu, "fin"]
    assert 1.5 < time.time() - depart < 6


def test_elle_se_referme_seule(lance):
    verifie_delai(lance)


def verifie_fenetre_fermee(lance):
    """La fenêtre du programme fermée devant une popup : le programme s'arrête, sans rien en dire."""
    i = lance("cocher", "simple")
    assert i.boite()["id"] == 1
    assert i.au_revoir() == OUI
    assert i.sortie() == 0 and i.sorties == []


def test_la_fenetre_fermee_devant_elle(lance):
    verifie_fenetre_fermee(lance)


def verifie_deux_taches(lance):
    """Une popup à la fois : celle d'une autre tâche attend que la première soit refermée."""
    i = lance("deux tâches")
    premiere = i.boite()
    time.sleep(0.15)
    assert i.etat(0)["dialog"] == premiere
    repond(i, 0)
    seconde = i.attend(lambda p: p.dernier.get("dialog", {}).get("id") == 2).dernier["dialog"]
    assert {premiere["title"], seconde["title"]} == {"Première", "Seconde"}
    repond(i, 1)
    i.attend(lambda p: p.fini)
    rendu = {"validé, bouton 1", "non validé, bouton 0"}
    assert {une.split(" : ")[1] for une in i.sorties[:2]} == rendu and i.sorties[2:] == ["fin"]


def test_deux_taches(lance):
    verifie_deux_taches(lance)


# --- les notifications --------------------------------------------------------------------------------------------------------

def notes(i):
    return i.etat(0).get("notices", [])


def verifie_notifications(lance):
    """Une notification n'arrête pas le programme. Elle est dans l'état le temps qu'elle dure, compté du premier état qui la
    donne ; la page la ferme avant si on le lui demande. Sans durée, elle reste jusque-là. Cinq au plus."""
    i = lance("note", "note courte", "note longue", "simple", "six notes", "simple")
    assert i.boite()["id"] == 1 and i.sorties == []
    lues = i.dernier["notices"]
    restes = [n.pop("left", None) for n in lues]
    assert lues == [{"id": 1, "nature": "success", "title": "Prêt", "text": "Le banc a fini.", "corner": "tr"},
                    {"id": 2, "nature": "", "title": "", "text": "Vite dit.", "corner": "bl"},
                    {"id": 3, "nature": "error", "title": "Reste", "text": "Jusqu'à ce qu'on la ferme.", "corner": "tl"}]
    assert 4000 < restes[0] <= 5000 and 0 < restes[1] <= 400 and restes[2] is None, restes
    time.sleep(0.45)
    encore = notes(i)
    assert [n["id"] for n in encore] == [1, 3] and encore[0]["left"] <= restes[0] - 400        # son temps est passé
    assert i.demande("POST", f"/answer?t={i.jeton}", {"notice": 1}) == OUI
    assert i.demande("POST", f"/answer?t={i.jeton}", {"notice": 99}) == OUI                     # déjà partie : rien à dire
    assert [n["id"] for n in notes(i)] == [3]
    repond(i, 0)
    assert i.attend(lambda p: p.dernier.get("dialog", {}).get("id") == 2)
    assert [(n["id"], n["title"]) for n in notes(i)] == [(k + 3, f"Note {k}") for k in range(2, 7)]  # les cinq dernières


def test_les_notifications(lance):
    verifie_notifications(lance)


def test_son_temps_court_quand_on_la_voit(lance):
    """Une fenêtre met un instant à s'ouvrir : le temps d'une notification ne passe pas sans personne pour la lire."""
    i = lance("note courte", "simple", bonjour=False)
    assert i.bonjour() == OUI
    time.sleep(0.6)                                                  # personne n'a encore demandé d'état
    assert [n["id"] for n in notes(i)] == [1]
    time.sleep(0.45)
    assert notes(i) == []


# --- sans fenêtre --------------------------------------------------------------------------------------------------------------

def console(lance, entree, *scenes):
    r = subprocess.run([lance.banc, "--console", *scenes], input=entree, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stderr == "", (r.returncode, r.stderr)
    return r.stdout


def verifie_sans_fenetre(lance):
    """Sans fenêtre, une popup passe par la console : sa nature, son titre et son texte ; ce qui se choisit l'est par son
    numéro ; une ligne vide garde le départ ; ce qui ne convient pas est redemandé ; la fin de la saisie vaut une popup
    refermée sans réponse."""
    assert console(lance, "", "simple", "sans bouton", "seule", "note", "note courte") == (
        'Banc : Bonjour "é" \\\nligne 2\nsimple : validé, bouton 1\n[Information] Banc : Un texte.\nsans bouton : non validé, bouton -1\n'
        "Banc : Un texte.\nseule : non validé, bouton -1\n[Réussite] Prêt : Le banc a fini.\nVite dit.\nfin\n")
    invite = "Oui (1), Non (0) ou Plus tard (2) ? "
    lu = console(lance, "5\noui\n2\n\n0\n", "riche", "riche", "riche", "riche")
    assert lu == ("[Avertissement] Banc : Un texte.\n" + (invite + "Répondez par le numéro d'un bouton.\n") * 2 + invite + "riche : non validé, bouton 2\n"
                  "[Avertissement] Banc : Un texte.\n" + invite + "riche : validé, bouton 1\n[Avertissement] Banc : Un texte.\n" + invite + "riche : non validé, bouton 0\n"
                  "[Avertissement] Banc : Un texte.\n" + invite + "\nriche : non validé, bouton -1\nfin\n"), lu
    # Des cases : elles se cochent par leur numéro, toutes d'un mot ; les règles du bouton A y valent aussi.
    lu = console(lance, "2 3\n4\n\ntout\n0\n1, 3\n", "cocher", "cocher", "une case")
    invite = "Les numéros à cocher (« tout » : toutes ; 0 : Annuler) : "
    liste = "Points : Un texte.\n  1. [x] Le capot est fermé\n  2. [ ] L'alimentation est branchée\n  3. [ ] Personne n'est à portée\n"
    manque = "Cochez toutes les cases pour continuer.\n"
    assert lu == (liste + invite + manque + invite + "Des numéros de la liste sont attendus, séparés par des espaces.\n" + invite + manque + invite +
                  "cocher : validé, bouton 1, cases 111, toutes\n" + liste + invite + "cocher : non validé, bouton 0, cases 100\n" +
                  liste.replace("[x]", "[ ]").replace("2. [ ]", "2. [x]") + invite + "une case : validé, bouton 1, cases 101\nfin\n"), lu
    # Une réponse : par son numéro, compté de un ; le départ est entre crochets.
    lu = console(lance, "\n4\n3\n0\n\n2\n", "choisir", "choisir", "choisir", "menu").splitlines()
    choix = "Le numéro de votre réponse (1 à 3 ; 0 : Annuler) [2] : "
    assert [x for x in lu if not x.startswith("  ") and x != "Cycle : Un texte."] == [
        choix + "choisir : validé, bouton 1, rang 1, « Normal »", choix + "Le numéro d'une réponse est attendu.", choix + "choisir : validé, bouton 1, rang 2, « Long »",
        choix + "choisir : non validé, bouton 0, rang 1, « Normal »", "Le numéro de votre réponse (1 à 3 ; 0 : Annuler) : Le numéro d'une réponse est attendu.",
        "Le numéro de votre réponse (1 à 3 ; 0 : Annuler) : menu : validé, bouton 1, rang 1, « Normal »", "fin"], lu
    # Un texte, un nombre.
    lu = console(lance, "Anne-Sophie\nZoé\n\n99\n3,5\n4\n", "saisir", "nombre", "entier").splitlines()
    assert lu == ["Nom : Un texte. [Ada] 8 caractères au plus.", "Nom : Un texte. [Ada] saisir : validé, bouton 1, « Zoé »", "Tension : Un texte. (V) [2.5] nombre : validé, bouton 1, 2.5",
                  "Voies : Un texte. [3] Un nombre de 1 à 8 est attendu.", "Voies : Un texte. [3] Un nombre entier est attendu, par exemple 12, -3 ou 0x1F.",
                  "Voies : Un texte. [3] entier : validé, bouton 1, 4", "fin"], lu
    assert console(lance, "", "secret").splitlines() == ["Code : Un texte. ", "secret : non validé, bouton -1, « 1234 »", "fin"]     # le départ d'un mot de passe ne s'y lit pas
    assert console(lance, "\n", "aucune case").splitlines()[1:] == ["Continuer (1) ou Annuler (0) ? aucune case : validé, bouton 1, cases , toutes", "fin"]


def test_sans_fenetre_la_console(lance):
    verifie_sans_fenetre(lance)


# --- des fautes posées dans les sources ------------------------------------------------------------------------------------------

FAUTES = [
    ("B rend 1", BOITES, "button = chosen == 0 ? 1 : chosen == 1 ? 0 : chosen;", "button = chosen == 0 ? 0 : chosen == 1 ? 1 : chosen;", verifie_boutons),
    ("un bouton inconnu est cru", BOITES, "answer_.button >= 0 && answer_.button < 3 ? answer_.button : -1", "answer_.button", verifie_boutons),
    ("sans bouton, rien ne la ferme", BOITES, "if (d_.buttons.empty() && d_.delay == 0) d_.cancel = true;", "", verifie_boutons),
    ("après B, les cases cochées comptent", BOITES, "return chosen == 0 || chosen > 1;", "return true;", verifie_cases),
    ("la dernière réponse ne se choisit pas", TRANSPORT, "static_cast<unsigned long>(rank) < r.dialogItems", "static_cast<unsigned long>(rank) + 1 < r.dialogItems", verifie_choix),
    ("une liste vide attend une réponse", BOITES, "d_.items.empty()) d_.need = 0;", "d_.items.empty()) d_.need = 1;", verifie_choix),
    ("le nombre saisi n'est pas borné", BOITES, "value = (std::min)((std::max)(typed, d_.low), d_.high);", "value = typed;", verifie_saisies),
    ("les bornes d'un entier ne le sont pas", BOITES, "const double first = std::ceil(d_.low), last = std::floor(d_.high);", "const double first = d_.low, last = d_.high;", verifie_saisies),
    ("l'image de la popup d'avant se lit encore", TRANSPORT, "if (r.dialogOpen && id == popupPicture(r.dialogId)) {", "if (r.dialogOpen && id.compare(0, 6, \"popup-\") == 0) {", verifie_image),
    ("une page muette retient le programme", TRANSPORT, "nowMs() > r.dialogUntil + kLateMs;", "nowMs() < 0;", verifie_delai),
    ("rien n'est laissé à la page", TRANSPORT, "nowMs() > r.dialogUntil + kLateMs;", "nowMs() > r.dialogUntil;", verifie_delai),
    ("A est supposé, cases vides", TRANSPORT, "(dialog.kind == \"popup\" || dialog.late > 0)", "true", verifie_delai),
    ("le temps d'une notification part trop tôt", TRANSPORT, "note.lasts = (std::max)(0LL, notice.lasts);",
     "note.lasts = (std::max)(0LL, notice.lasts); if (note.lasts > 0) note.until = nowMs() + note.lasts;", test_son_temps_court_quand_on_la_voit),
    ("une notification ne se ferme pas", TRANSPORT, "return one.id == which; }", "return one.id == which && one.id == 0; }", verifie_notifications),
    ("les notifications s'empilent", TRANSPORT, "if (r.notes.size() > kNotices) r.notes.erase(r.notes.begin());", "", verifie_notifications),
    ("la règle des cases ne vaut pas dans la console", BOITES, "if (d_.need == 2 && static_cast<std::size_t>(count) < on.size())", "if (d_.need == 3)", verifie_sans_fenetre),
]


@pytest.mark.parametrize("nom,source,ancre,remplace,verification", FAUTES, ids=[f[0] for f in FAUTES])
def test_les_essais_voient_les_fautes(tmp_path, lance, objets, nom, source, ancre, remplace, verification):
    with open(source, encoding="utf-8") as f:
        texte = f.read()
    assert texte.count(ancre) == 1, (nom, texte.count(ancre))
    fautive = tmp_path / os.path.basename(source)
    fautive.write_text(texte.replace(ancre, remplace), encoding="utf-8")
    change = BANC if source == BOITES else TRANSPORT
    neuf = objet(tmp_path, BANC if source == BOITES else str(fautive), "-O0", avant=(str(tmp_path),))
    lance.banc = lie(tmp_path, [neuf if s == change else o for s, o in objets.items()])

    def fautif(*scenes, **k):
        return lance(*scenes, exe=lance.banc, **k)

    fautif.banc = lance.banc
    with pytest.raises(AssertionError):
        verification(fautif)


# --- sous ASan et UBSan ------------------------------------------------------------------------------------------------------------

def test_sous_asan(tmp_path, lance):
    """Les mêmes, le banc compilé avec ASan et UBSan : ni mémoire mal lue, ni calcul indéfini."""
    exe = lie(tmp_path, tous(tmp_path, *ASAN).values(), *ASAN)

    def surveille(*scenes, **k):
        return lance(*scenes, exe=exe, **k)

    surveille.banc = exe
    for verification in (verifie_boutons, verifie_cases, verifie_choix, verifie_saisies, verifie_image, verifie_delai, verifie_fenetre_fermee, verifie_deux_taches, verifie_notifications, verifie_sans_fenetre):
        verification(surveille)
