"""Les propriétés des éléments de l'IHM, au plus près (format 47 des VI) : ce que flrt::property (resources/fl_panel.h) fait
des lectures et des écritures d'un nœud « Propriétés », par le banc tests/banc_proprietes.cpp, un petit programme fait
comme le code généré. Les essais jouent la page, et lui donnent ses ordres par sa commande « ordre ».

Ce que la page reçoit : rien tant que le diagramme n'a pas écrit ; puis la propriété, avec l'état, sous son identifiant
(« v2.max », « #e3.text ») ; une fois par changement ; à une page qui arrive plus tard aussi. Ce que le diagramme relit :
le réglage de la fiche, puis ce qu'il a écrit. Les valeurs : un flottant, un entier ramené dans ses bornes, un texte, un
booléen, un choix et une couleur ramenés à ce que la table admet ; le réglage absent — « pas un nombre », un entier
négatif —, que la page reçoit « null ». La fenêtre ne règle pas une propriété. Plusieurs fils écrivent la même. Puis
depuis la face-avant de l'éditeur, sans fenêtre, des fautes posées dans la source, et le tout sous ASan et UBSan.

    python3 -m pytest tests/test_proprietes_transport.py
"""
import json
import os
import shutil
import subprocess
import time

import pytest

from harness import ROOT
from test_evenements_transport import Labo
from test_ihm_transport import ASAN, Ihm, VITE, WARNINGS

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
BANC = os.path.join(HERE, "banc_proprietes.cpp")
PANNEAU = os.path.join(RESOURCES, "fl_panel.h")


def compile_(d, name, *flags, racine=RESOURCES):
    """Le banc, compilé avec le runtime du dossier « racine » : celui du dépôt, ou une copie où une faute est posée."""
    exe = os.path.join(str(d), name)
    sources = [os.path.join(racine, x) for x in ("panel_transport.cpp", "link_transport.cpp", "ihm_transport.cpp")]
    r = subprocess.run(["g++", "-std=c++17", *flags, "-I", racine, "-o", exe, BANC, *sources, "-pthread"], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_proprietes"), "banc_proprietes", "-O1", *WARNINGS)


@pytest.fixture(scope="module")
def banc_asan(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_proprietes_asan"), "banc_proprietes_asan", *ASAN)


class Page(Ihm):
    """Le banc lancé, la page que l'essai joue, et ce que le diagramme dit avoir fait."""

    def ordonne(self, ordre):
        """Donne un ordre au diagramme, et attend qu'il l'ait exécuté."""
        deja = self.sorties.count("fait " + ordre)
        code, reponse = self.regle("v1", ordre)
        assert code == 200 and reponse["ok"] is True, (code, reponse)
        self.attend_sortie(lambda lignes: lignes.count("fait " + ordre) > deja)

    def attend_sortie(self, condition, delai=15):
        limite = time.time() + delai
        while time.time() < limite:
            if condition(list(self.sorties)):
                return
            assert self.p.poll() is None, (self.p.returncode, self.sorties, self.erreurs)
            time.sleep(0.002)
        raise AssertionError(("pas à temps", self.sorties, self.erreurs))

    def lus(self):
        """Ce que le diagramme a lu, dans l'ordre : « lu <id> <valeur> » sans son premier mot."""
        return [ligne[3:] for ligne in list(self.sorties) if ligne.startswith("lu ")]

    def proprietes(self):
        """Ce que la page a reçu de propriétés : les valeurs dont l'identifiant porte un point."""
        return {k: v for k, v in self.valeurs.items() if "." in k}

    def recoit(self, ident, delai=5):
        """Relit l'état jusqu'à ce que cette propriété y soit, et rend sa valeur."""
        self.attend(lambda p: ident in p.valeurs, delai=delai)
        return self.valeurs[ident]

    def voit(self, ident, valeur, delai=5):
        """Relit l'état jusqu'à ce que cette propriété y ait cette valeur."""
        self.attend(lambda p: ident in p.valeurs and p.valeurs[ident] == valeur and type(p.valeurs[ident]) is type(valeur), delai=delai)


@pytest.fixture
def lance(banc):
    """Lance le banc ; ce qui tourne encore à la fin de l'essai est arrêté."""
    lances = []

    def lanceur(*args, exe=None, **k):
        lances.append(Page(exe or banc, *args, **k))
        return lances[-1]

    yield lanceur
    for i in lances:
        i.tue()


def arrete(i, code=0):
    """Presse « stop » : le diagramme sort de sa boucle ; la page s'en va, et le programme finit."""
    assert i.regle("v4", True)[1]["ok"] is True
    i.attend(lambda p: p.fini)
    i.au_revoir()
    assert i.sortie() == code, (i.sorties, i.erreurs)


# ----------------------------------------------------------------------------------------------------------------------
# Ce qui part, et quand
# ----------------------------------------------------------------------------------------------------------------------

def verifie_avant_ecriture(lance):
    i = lance(env=VITE)
    i.ordonne("D v2.max")
    i.ordonne("S #e3.text")
    i.ordonne("ecrite v2.max")
    i.etat(since=0)
    assert i.lus() == ["v2.max 10", "#e3.text fiche"]
    assert "ecrite v2.max non" in i.sorties
    assert i.proprietes() == {}, i.valeurs
    assert set(i.valeurs) == {"v1", "v3", "v4", "v5"}
    arrete(i)


def test_rien_ne_part_avant_une_ecriture(lance):
    """Une propriété que le diagramme lit sans l'avoir écrite rend le réglage de la fiche — celui que le nœud a reçu à la
    compilation —, et la page ne reçoit rien : elle garde ce que sa fiche dit, élément par élément."""
    verifie_avant_ecriture(lance)


def verifie_ecriture(lance):
    i = lance(env=VITE)
    i.ordonne("d v2.max 12.5")
    assert i.recoit("v2.max") == 12.5
    i.ordonne("s #e3.text Vitesse du vent, en nœuds")
    assert i.recoit("#e3.text") == "Vitesse du vent, en nœuds"
    i.ordonne("b v2.readout 1")
    assert i.recoit("v2.readout") is True
    i.ordonne("i v2.digits 3 0 12")
    assert i.recoit("v2.digits") == 3
    i.ordonne("D v2.max")
    i.ordonne("S #e3.text")
    i.ordonne("B v2.readout")
    i.ordonne("I v2.digits")
    i.ordonne("ecrite v2.max")
    assert i.lus() == ["v2.max 12.5", "#e3.text Vitesse du vent, en nœuds", "v2.readout vrai", "v2.digits 3"]
    assert "ecrite v2.max oui" in i.sorties
    arrete(i)


def test_une_ecriture_arrive_avec_l_etat(lance):
    """Une propriété écrite part avec le prochain état, parmi les valeurs, sous son identifiant : « v2.max » pour les
    éléments qui montrent la variable v2, « #e3.text » pour l'élément nommé e3. Un flottant, un texte avec ses accents, un
    booléen, un entier ; et le diagramme relit ce qu'il a écrit."""
    verifie_ecriture(lance)


def verifie_premiere_ecriture(lance):
    i = lance(env=VITE)
    i.ordonne("d v2.max 10")           # le réglage de la fiche, tel quel
    assert i.recoit("v2.max") == 10
    i.ordonne("s v2.unit fiche")
    assert i.recoit("v2.unit") == "fiche"
    arrete(i)


def test_la_premiere_ecriture_part_meme_egale_a_la_fiche(lance):
    """Écrire pour la première fois la valeur même de la fiche part quand même : plusieurs éléments peuvent montrer la
    même variable sous des réglages différents, et tous prennent alors celui-là."""
    verifie_premiere_ecriture(lance)


def verifie_meme_valeur(lance):
    i = lance(env=VITE)
    i.ordonne("d v2.max 3")
    assert i.recoit("v2.max") == 3
    avant = i.demande("POST", f"/set?t={i.jeton}", {"id": "v1", "value": "D v2.max"})[1]["version"]
    i.ordonne("d v2.max 3")            # la même : rien ne repart
    i.ordonne("d v2.yMin nan")         # « pas un nombre », deux fois : la seconde ne repart pas non plus
    assert i.recoit("v2.yMin") is None
    apres_nan = i.version
    i.ordonne("d v2.yMin nan")
    i.ordonne("d v2.autre 1")
    assert i.recoit("v2.autre") == 1
    # Ce qui a changé depuis l'écriture de « pas un nombre » : l'autre propriété, la commande et le compte des ordres ;
    # ni « v2.max », ni « v2.yMin ».
    st = i.etat(since=apres_nan)
    assert "v2.yMin" not in st["values"] and "v2.max" not in st["values"], st
    st = i.etat(since=avant)
    assert "v2.max" not in st["values"], st
    arrete(i)


def test_la_meme_valeur_ne_repart_pas(lance):
    """Écrire deux fois la même valeur ne réveille pas la page la seconde fois — un diagramme écrit volontiers une
    propriété à chaque tour de sa boucle. De même pour « pas un nombre », par lequel un nombre dit « réglage absent » :
    deux « pas un nombre » sont la même valeur."""
    verifie_meme_valeur(lance)


def verifie_rafale(lance):
    i = lance(env=VITE)
    i.ordonne("rafale v2.max 500")
    i.voit("v2.max", 500)
    i.ordonne("D v2.max")
    assert i.lus() == ["v2.max 500"]
    arrete(i)


def test_une_rafale_laisse_la_derniere_valeur(lance):
    """Cinq cents écritures coup sur coup : la page n'en voit pas chacune (l'état part trente fois par seconde au plus),
    mais elle finit sur la dernière, celle que le diagramme relit."""
    verifie_rafale(lance)


def verifie_page_tardive(lance):
    i = lance(env=VITE)
    i.ordonne("d v2.max 7")
    i.ordonne("D v2.min")              # lue, jamais écrite
    assert i.recoit("v2.max") == 7
    # Une seconde page arrive, et demande tout.
    assert i.bonjour("p2") == (200, {"ok": True})
    code, st = i.demande("GET", f"/state?since=0&t={i.jeton}&page=p2")
    assert code == 200 and st["values"]["v2.max"] == 7, st
    assert "v2.min" not in st["values"], st
    i.au_revoir("p2")
    i.page = "p1"
    arrete(i)


def test_une_page_qui_arrive_plus_tard_la_recoit(lance):
    """Une page qui se présente après l'écriture — la fenêtre rechargée — reçoit la propriété avec son premier état ; une
    propriété seulement lue n'y est toujours pas."""
    verifie_page_tardive(lance)


# ----------------------------------------------------------------------------------------------------------------------
# Les valeurs
# ----------------------------------------------------------------------------------------------------------------------

def verifie_entiers(lance):
    i = lance(env=VITE)
    for ordre, attendu in (("i #e3.w 5 10 10000", 10), ("i #e3.w 20000 10 10000", 10000), ("i #e3.w 640 10 10000", 640), ("i #e3.w -7 10 10000", None)):
        i.ordonne(ordre)
        i.voit("#e3.w", attendu)
    i.ordonne("I #e3.w")               # absent : la page reçoit « null », le diagramme relit −1
    i.ordonne("i #e3.w 0 0 12")
    i.voit("#e3.w", 0)
    i.ordonne("I #e3.w")
    assert i.lus() == ["#e3.w -1", "#e3.w 0"]
    arrete(i)


def test_un_entier_reste_dans_ses_bornes(lance):
    """Un entier écrit est ramené dans les bornes que la table des éléments donne à son réglage (une largeur de 10 à
    10 000 pixels) ; négatif, il dit « réglage absent » — la largeur d'office : le diagramme relit −1, et la page reçoit
    « null » ; zéro reste zéro quand la borne basse est zéro (aucune décimale)."""
    verifie_entiers(lance)


def verifie_nombres(lance):
    i = lance(env=VITE)
    i.ordonne("a v2.step 0.25 0")
    assert i.recoit("v2.step") == 0.25
    i.ordonne("a v2.step 0 0")         # un pas nul n'en est pas un : réglage absent
    i.voit("v2.step", None)
    i.ordonne("a v2.step -3 0")
    i.ordonne("D v2.step")
    i.ordonne("a v2.step 2 0")
    i.voit("v2.step", 2)
    i.ordonne("a v2.step inf 0")       # l'infini dépasse tout plancher, et n'est le pas de rien : le diagramme le relit absent
    i.voit("v2.step", None)
    i.ordonne("D v2.step")
    i.ordonne("n v2.max -1e300")
    assert i.recoit("v2.max") == -1e300
    for infini in ("inf", "-inf", "nan"):
        i.ordonne("n v2.max 1")
        i.voit("v2.max", 1)
        i.ordonne(f"n v2.max {infini}")
        i.voit("v2.max", None)
        i.ordonne("D v2.max")
    assert i.lus() == ["v2.step nan", "v2.step nan", "v2.max nan", "v2.max nan", "v2.max nan"]
    arrete(i)


def test_un_nombre_absent_n_est_pas_un_nombre(lance):
    """Un nombre qui doit dépasser un plancher (un pas, strictement positif) et ne le dépasse pas devient « pas un
    nombre » : le réglage absent, que la page reçoit « null ». L'infini n'est le réglage de rien : absent lui aussi, et
    le diagramme relit « pas un nombre ». Un autre nombre passe tel quel."""
    verifie_nombres(lance)


def verifie_choix(lance):
    i = lance(env=VITE)

    def ecrit(verbe, ident, texte, attendu, autres):
        # Une autre valeur d'abord, que la page voit : ce qui suit est alors bien l'effet de l'écriture essayée.
        autre = next(x for x in autres if x != attendu)
        i.ordonne(f"{verbe} {ident} {autre}")
        i.voit(ident, autre)
        i.ordonne(f"{verbe} {ident} {texte}" if texte else f"{verbe} {ident}")
        i.voit(ident, attendu)

    for texte, attendu in (("v", "v"), ("debout", ""), ("h", "h"), ("", ""), ("V", ""), (" h", "")):
        ecrit("c", "v2.dir", texte, attendu, ("h", "v"))
    for texte, attendu in (("amber", "amber"), ("#c00", "#c00"), ("#1A2b3C", "#1A2b3C"), ("violet", ""), ("Red", ""), ("#12", ""), ("#12345", ""),
                           ("#12345g", ""), ("1234567", ""), ("#1234567", ""), ("", "")):
        ecrit("k", "v2.color", texte, attendu, ("red", "green"))
    i.ordonne("k v2.color blue")
    i.ordonne("S v2.color")
    i.ordonne("c v2.dir debout")
    i.ordonne("S v2.dir")
    assert i.lus() == ["v2.color blue", "v2.dir "]
    arrete(i)


def test_un_choix_et_une_couleur_sont_ceux_de_la_table(lance):
    """Un choix écrit est l'une des valeurs que la table donne à son réglage, à la lettre près ; une couleur, l'un de ses
    noms, ou « #c00 », « #c00000 ». Toute autre valeur devient le texte vide — le réglage absent —, que le diagramme
    relit : ce qu'il lit est ce que la fenêtre montre."""
    verifie_choix(lance)


def verifie_textes(lance):
    i = lance(env=VITE)
    i.ordonne("s #titre.text Température (°C) — « cuve » ≤ 85")
    assert i.recoit("#titre.text") == "Température (°C) — « cuve » ≤ 85"
    i.ordonne("s #titre.text")         # le texte vide
    i.voit("#titre.text", "")
    i.ordonne("S #titre.text")
    assert i.lus() == ["#titre.text "]
    i.ordonne("b v2.hideLabel 1")
    i.ordonne("b v2.hideLabel 0")
    i.voit("v2.hideLabel", False)
    arrete(i)


def test_un_texte_et_un_booleen(lance):
    """Un texte voyage en UTF-8, avec ses accents, ses guillemets et ses signes ; le texte vide aussi. Un booléen revient
    à faux comme il est passé à vrai."""
    verifie_textes(lance)


def verifie_fenetre(lance):
    i = lance(env=VITE)
    i.ordonne("d v2.max 4")
    assert i.recoit("v2.max") == 4
    code, reponse = i.regle("v2.max", 99)
    assert code == 200 and reponse["ok"] is False and "ne se règle pas" in reponse["error"], reponse
    code, reponse = i.regle("v2.jamais", 1)
    assert code == 200 and reponse["ok"] is False, reponse
    i.ordonne("D v2.max")
    assert i.lus() == ["v2.max 4"]
    arrete(i)


def test_la_fenetre_ne_regle_pas_une_propriete(lance):
    """Une propriété se lit dans la fenêtre et ne s'y règle pas : c'est le diagramme qui l'écrit. La demande est refusée,
    en disant pourquoi, et la propriété garde sa valeur."""
    verifie_fenetre(lance)


def verifie_un_seul_emplacement(lance):
    i = lance(env=VITE)
    i.ordonne("D v2.max 3")            # le premier nœud donne 3 pour réglage de la fiche
    i.ordonne("D v2.max 99")           # un second en donnerait 99 : la propriété existe déjà
    i.ordonne("d v2.max 5")
    i.ordonne("D v2.max 99")
    assert i.lus() == ["v2.max 3", "v2.max 3", "v2.max 5"]
    i.etat(since=0)
    assert i.proprietes() == {"v2.max": 5}
    arrete(i)


def test_une_propriete_n_a_qu_un_emplacement(lance):
    """Deux nœuds qui nomment la même propriété, dans deux VI, retrouvent le même emplacement : ce que l'un écrit, l'autre
    le lit, et la page ne la reçoit qu'une fois. Le réglage de la fiche est celui du premier qui s'en sert."""
    verifie_un_seul_emplacement(lance)


def verifie_fils(lance, combien=3000):
    i = lance(env=VITE)
    i.ordonne(f"fils v2.max {combien}")
    lu = i.lus()
    assert len(lu) == 1 and lu[0] in [f"v2.max {1000 * t + combien}" for t in range(4)], lu
    i.voit("v2.max", int(lu[0].split()[1]))
    arrete(i)


def test_plusieurs_fils_ecrivent_la_meme_propriete(lance):
    """Quatre tâches écrivent et relisent la même propriété, trois mille fois chacune, pendant que le serveur rassemble
    des états : elle finit sur la dernière écriture de l'une d'elles, et la page reçoit cette valeur-là."""
    verifie_fils(lance)


# ----------------------------------------------------------------------------------------------------------------------
# Sans fenêtre, et depuis la face-avant de l'éditeur
# ----------------------------------------------------------------------------------------------------------------------

def test_sans_fenetre(banc):
    """Un programme qui n'ouvre aucune fenêtre lit et écrit ses propriétés de même : personne ne les montre."""
    r = subprocess.run([banc, "--sans-fenetre", "--ordres=D v2.max;d v2.max 2.5;D v2.max;s #e3.text bonjour;S #e3.text;I #e3.w"], capture_output=True, text=True,
                       timeout=60)
    assert r.returncode == 0, r.stderr
    assert [x[3:] for x in r.stdout.splitlines() if x.startswith("lu ")] == ["v2.max 10", "v2.max 2.5", "#e3.text bonjour", "#e3.w 200"]


def verifie_labo(banc, tmp_path):
    e = Labo(banc, tmp_path / "face", "--ordres=d v2.max 6;s #d1.text Mesures")
    try:
        e.regle("v1", "i v5.digits 2 0 12")
        e.regle("v1", "D v2.min")
        e.regle("v4", True)
        code, lignes, erreur = e.fin()
    finally:
        e.tue()
    assert code == 0, (lignes, erreur)
    assert lignes == ["banc : départ", "fait d v2.max 6", "fait s #d1.text Mesures", "fait i v5.digits 2 0 12", "lu v2.min 10", "fait D v2.min", "banc : fin"]
    with open(tmp_path / "face" / "final.json", encoding="utf-8") as f:
        final = json.load(f)
    proprietes = {k: v for k, v in final["values"].items() if "." in k}
    assert proprietes == {"v2.max": 6, "#d1.text": "Mesures", "v5.digits": 2}, final


def test_depuis_la_face_avant_de_l_editeur(banc, tmp_path):
    """Un VI exécuté depuis sa face-avant écrit ses propriétés de même : l'éditeur les lit avec l'état, et les dernières
    valeurs que le programme laisse en finissant (final.json) les portent — celles qu'il a écrites, pas celle qu'il n'a que
    lue."""
    verifie_labo(banc, tmp_path)


# ----------------------------------------------------------------------------------------------------------------------
# Des fautes posées dans la source, que ces essais doivent voir
# ----------------------------------------------------------------------------------------------------------------------

FAUTES = [
    ("la première écriture ne part pas si elle vaut la fiche", "        if (written_ && property_same(value_, v)) return;\n",
     "        if (property_same(value_, v)) return;\n", verifie_premiere_ecriture),
    ("la même valeur repart", "        if (written_ && property_same(value_, v)) return;\n", "", verifie_meme_valeur),
    ("une écriture ne prend pas de version", "        written_ = true;\n        changed_ = fl::panel::nextVersion();\n", "        written_ = true;\n",
     verifie_ecriture),
    ("une propriété seulement lue part quand même", "            if (!written_ || changed <= since) return false;\n            copy = value_;",
     "            if (written_ && changed <= since) return false;\n            copy = value_;", verifie_avant_ecriture),
    ("deux « pas un nombre » diffèrent", "        if (std::isnan(a) && std::isnan(b)) return true;\n", "", verifie_meme_valeur),
    ("un entier négatif est ramené à la borne basse", "    if (v < 0) return -1;\n", "", verifie_entiers),
    ("un entier trop grand passe", "return v < lowest ? lowest : v > highest ? highest : v;", "return v < lowest ? lowest : v;", verifie_entiers),
    ("un entier trop petit passe", "return v < lowest ? lowest : v > highest ? highest : v;", "return v > highest ? highest : v;", verifie_entiers),
    ("un pas nul est gardé", "    return std::isfinite(v) && v > floor ? v : std::numeric_limits<double>::quiet_NaN();",
     "    return std::isfinite(v) && v >= floor ? v : std::numeric_limits<double>::quiet_NaN();", verifie_nombres),
    ("un pas infini est gardé", "    return std::isfinite(v) && v > floor ? v : std::numeric_limits<double>::quiet_NaN();",
     "    return v > floor ? v : std::numeric_limits<double>::quiet_NaN();", verifie_nombres),
    ("l'infini passe pour un nombre", "    return std::isfinite(v) ? v : std::numeric_limits<double>::quiet_NaN();", "    return v;", verifie_nombres),
    ("un nombre absent part « NaN »", "        if (!std::isfinite(v)) {\n            json += \"null\";\n            return;\n        }\n", "", verifie_nombres),
    ("un entier absent part tel quel", "        if (v < 0) {\n            json += \"null\";\n            return;\n        }\n", "", verifie_entiers),
    ("un choix inconnu passe", "    for (const char* a : allowed)\n        if (v == a) return v;\n    return std::string();\n", "    (void)allowed;\n    return v;\n",
     verifie_choix),
    ("une couleur de longueur quelconque passe", "    if ((v.size() != 4 && v.size() != 7) || v[0] != '#') return std::string();\n",
     "    if (v.empty() || v[0] != '#') return std::string();\n", verifie_choix),
    ("une couleur sans son dièse passe", "    if ((v.size() != 4 && v.size() != 7) || v[0] != '#') return std::string();\n",
     "    if (v.size() != 4 && v.size() != 7) return std::string();\n", verifie_choix),
    ("une couleur aux chiffres faux passe", "        if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F'))) return std::string();\n",
     "        (void)c;\n", verifie_choix),
    ("un nom de couleur inconnu de la table passe", "    for (const char* a : names)\n        if (v == a) return v;\n", "    if (v.size() > 2 && v[0] != '#') return v;\n    (void)names;\n",
     verifie_choix),
    ("chaque nœud a son emplacement", "    if (found == book.all.end()) found = book.all.emplace(id, new Property<T>(id, name, initial)).first;\n",
     "    if (found == book.all.end() || true) {\n        book.all[id] = new Property<T>(id, name, initial);\n        found = book.all.find(id);\n    }\n",
     verifie_un_seul_emplacement),
    ("le diagramme ne relit pas ce qu'il écrit", "        value_ = v;\n        written_ = true;\n", "        written_ = true;\n", verifie_ecriture),
]


@pytest.mark.parametrize("nom,ancre,remplace,verification", FAUTES, ids=[f[0] for f in FAUTES])
def test_les_essais_voient_les_fautes(tmp_path, lance, nom, ancre, remplace, verification):
    """Chaque faute change un texte de fl_panel.h, qui s'y trouve exactement une fois ; la vérification nommée doit la voir."""
    with open(PANNEAU, encoding="utf-8") as f:
        source = f.read()
    assert source.count(ancre) == 1, (nom, source.count(ancre))
    # Une copie du runtime, où le fichier fautif remplace le bon : un en-tête en inclut un autre du même dossier, et
    # c'est la copie entière qu'il faut pour que tous prennent le fautif.
    d = tmp_path / "src"
    d.mkdir()
    for fichier_du_runtime in os.listdir(RESOURCES):
        if fichier_du_runtime.endswith((".h", ".cpp")):
            shutil.copyfile(os.path.join(RESOURCES, fichier_du_runtime), d / fichier_du_runtime)
    (d / os.path.basename(PANNEAU)).write_text(source.replace(ancre, remplace), encoding="utf-8")
    mutant = compile_(tmp_path, "mutant", "-O0", racine=str(d))

    def lanceur(*args, **k):
        return lance(*args, exe=mutant, **k)

    with pytest.raises((AssertionError, OSError, ValueError, KeyError, pytest.fail.Exception)):
        verification(lanceur)


def test_sous_asan_et_ubsan(banc_asan, tmp_path):
    """Les mêmes scénarios, le banc compilé avec ASan et UBSan : aucune erreur de mémoire ni comportement indéfini, dans
    les propriétés comme dans les fils qui les écrivent et le serveur qui les lit."""
    lances = []

    def lanceur(*args, **k):
        lances.append(Page(banc_asan, *args, **k))
        return lances[-1]

    try:
        verifie_avant_ecriture(lanceur)
        verifie_ecriture(lanceur)
        verifie_premiere_ecriture(lanceur)
        verifie_meme_valeur(lanceur)
        verifie_rafale(lanceur)
        verifie_page_tardive(lanceur)
        verifie_entiers(lanceur)
        verifie_nombres(lanceur)
        verifie_choix(lanceur)
        verifie_textes(lanceur)
        verifie_fenetre(lanceur)
        verifie_un_seul_emplacement(lanceur)
        verifie_fils(lanceur, combien=800)
        verifie_labo(banc_asan, tmp_path)
    finally:
        for i in lances:
            i.tue()
    for i in lances:
        assert not [x for x in i.erreurs if "Sanitizer" in x or "runtime error" in x], i.erreurs
