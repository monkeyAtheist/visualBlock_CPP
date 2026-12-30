"""Les méthodes de l'IHM, au plus près (format 52 des VI) : ce que flrt::method_… (resources/fl_panel.h) fait des appels d'un
nœud « Méthode », par le banc tests/banc_proprietes.cpp, un petit programme fait comme le code généré. Les essais jouent la
page, et donnent ses ordres au banc par sa commande « ordre ».

Ce que la page reçoit : un ordre pour un élément, avec l'état qui suit, une seule fois — une page qui arrive ne le refait
pas ; le même ordre au même élément remplace celui d'avant. Un graphe effacé ne rend plus ses anciennes écritures, et dit où
les suivantes commencent. Une commande reprend sa valeur initiale sans qu'il en naisse un événement. « Fermer la fenêtre »
le dit à la page, et le programme finit comme si l'utilisateur l'avait fermée, qu'elle s'en aille ou non. Puis sans fenêtre,
depuis la face-avant de l'éditeur, avec plusieurs fils, des fautes posées dans la source, et le tout sous ASan et UBSan.

    python3 -m pytest tests/test_methodes_transport.py
"""
import json
import os
import shutil
import subprocess
import time

import pytest

from harness import ROOT
from test_evenements_transport import JETON
from test_ihm_transport import VITE, arguments, env_navigateur, menage, pid_du_navigateur, posix, vivant  # noqa: F401
from test_proprietes_transport import Page, arrete, banc, banc_asan, compile_, lance  # noqa: F401

RESOURCES = os.path.join(ROOT, "resources")
HANDOFF = {"FILAIRE_IHM_HANDOFF_MS": "200", "FILAIRE_IHM_GONE_MS": "200"}


def appels(st):
    """Les ordres que porte un état, sans l'instant d'un graphe effacé."""
    return [{k: v for k, v in o.items() if k != "t"} for o in st.get("calls", [])]


def donnes(i, delai=5):
    """Relit l'état jusqu'à ce qu'il porte un ordre, et rend ceux qu'il porte."""
    limite = time.time() + delai
    while time.time() < limite:
        if o := appels(i.etat()):
            return o
    raise AssertionError(("aucun ordre", i.sorties))


def depuis(i, version=0, page=None):
    """Un état entier, sans déranger ce que la page a lu."""
    code, st = i.demande("GET", f"/state?since={version}&t={i.jeton}&page={page or i.page}")
    assert code == 200, (code, st)
    return st


# ----------------------------------------------------------------------------------------------------------------------
# Un ordre pour un élément
# ----------------------------------------------------------------------------------------------------------------------

def verifie_une_fois(lance):
    i = lance(env=VITE)
    assert "calls" not in depuis(i)
    i.ordonne("clavier v3")
    assert donnes(i) == [{"id": "v3", "do": "focus"}]
    assert "calls" not in i.etat() and "calls" not in depuis(i), i.dernier
    # Une page qui arrive — la fenêtre rechargée — ne refait pas ce qui est fait ; un ordre nouveau lui vient.
    assert i.au_revoir() == (200, {"ok": True}) and i.bonjour("p2") == (200, {"ok": True})
    assert "calls" not in depuis(i, page="p2")
    i.ordonne("ligne #Journal 12")
    assert donnes(i) == [{"id": "#Journal", "do": "scroll", "line": 12}]
    i.ordonne("ligne #Journal -7")                                        # toute ligne d'avant la première : la dernière
    assert donnes(i) == [{"id": "#Journal", "do": "scroll", "line": -1}]
    arrete(i)


def test_un_ordre_part_une_fois(lance):
    """Donner le clavier, montrer une ligne : l'ordre part avec le prochain état, et ne repart pas — ni à la page qui l'a lu,
    ni à celle qui arrive ensuite et demande tout."""
    verifie_une_fois(lance)


def verifie_page_en_retard(lance):
    i = lance("--ordres=clavier v3;ligne #a 4", env=VITE, bonjour=False)
    assert i.bonjour() == (200, {"ok": True})
    i.attend_sortie(lambda lignes: "fait ligne #a 4" in lignes)
    assert appels(depuis(i)) == [{"id": "v3", "do": "focus"}, {"id": "#a", "do": "scroll", "line": 4}]
    arrete(i)


def test_un_ordre_d_avant_la_page_l_attend(lance):
    """Ce que le diagramme a ordonné avant que la page ne lise son premier état n'est pas perdu : le premier état le porte."""
    verifie_page_en_retard(lance)


def verifie_seul(lance):
    i = lance("--ordres=tard v3 300", env=VITE)
    i.etat()
    assert donnes(i) == [{"id": "v3", "do": "focus"}]
    arrete(i)


def test_un_ordre_seul_part_aussitot(lance):
    """Un ordre que rien n'accompagne, ni valeur ni réglage, réveille la page à lui seul : elle avait déjà tout lu."""
    verifie_seul(lance)


def verifie_dernier(lance):
    i = lance(env=VITE)
    i.etat()
    for ordre in ("ligne v3 1", "clavier v3", "ligne #a 2", "ligne v3 5", "clavier #a"):
        i.ordonne(ordre)
    # Une ligne par élément et par méthode, la dernière demandée, à sa place parmi les autres.
    assert appels(i.etat()) == [{"id": "v3", "do": "focus"}, {"id": "#a", "do": "scroll", "line": 2}, {"id": "v3", "do": "scroll", "line": 5}, {"id": "#a", "do": "focus"}]
    arrete(i)


def test_le_dernier_ordre_l_emporte(lance):
    """Une boucle qui redonne le même ordre au même élément à chaque tour n'en fait pas une file : le dernier remplace celui
    d'avant, et passe après ce qui a été demandé entre-temps. Deux éléments, deux méthodes se suivent dans l'ordre."""
    verifie_dernier(lance)


def verifie_apres_les_valeurs(lance):
    i = lance(env=VITE)
    avant = i.etat()["version"]
    i.ordonne("s v3.label Consigne")
    i.ordonne("clavier v3")
    st = i.etat()
    assert st["values"]["v3.label"] == "Consigne" and appels(st) == [{"id": "v3", "do": "focus"}], st
    # Un état redemandé depuis la version d'avant l'ordre le porte encore : la réponse d'avant s'est peut-être perdue.
    assert appels(depuis(i, version=avant)) == [{"id": "v3", "do": "focus"}]
    arrete(i)


def test_un_ordre_vient_avec_ce_qui_le_precede(lance):
    """Un réglage écrit juste avant un ordre arrive avec lui, dans le même état : montrer un élément caché, puis lui donner le
    clavier. Une page dont la réponse s'est perdue redemande depuis la même version, et le reçoit."""
    verifie_apres_les_valeurs(lance)


# ----------------------------------------------------------------------------------------------------------------------
# Ce que la méthode change dans le programme
# ----------------------------------------------------------------------------------------------------------------------

def verifie_remettre(lance):
    i = lance(env=VITE)
    assert i.regle("v3", 40)[1]["ok"] is True
    i.attend(lambda p: p.valeurs.get("v3") == 40)
    i.ordonne("remet v3 v9")                                              # « v9 » n'est la variable de rien
    i.attend(lambda p: p.valeurs.get("v3") == 2.5)
    assert "calls" not in i.dernier                                      # le programme l'a fait : la page n'a que la valeur
    arrete(i)


def test_une_commande_reprend_sa_valeur_initiale(lance):
    """La commande que l'utilisateur a réglée reprend la valeur de sa fiche, et la page la reçoit comme une écriture du
    diagramme : la page n'a rien à faire d'autre. Une variable que le programme n'a pas ne gêne pas les autres."""
    verifie_remettre(lance)


def verifie_effacer(lance):
    i = lance(env=VITE, traced={"v5": 100})
    for _ in range(3):
        i.ordonne("remet v3")
    i.attend(lambda p: p.valeurs.get("v5") == 3)
    trace = depuis(i)["trails"]["v5"]
    assert trace["at"] == 0 and trace["p"][1::2] == [1, 2, 3], trace
    avant = i.version
    i.ordonne("efface v5 v5 v3")
    assert donnes(i) == [{"id": "v5", "do": "clear", "trails": {"v5": 3, "v3": 0}}]
    i.attend(lambda p: p.valeurs.get("v5") == 4)
    # Ce que le programme en rend désormais : ce qui a suivi, à partir de son rang, même à qui demande tout.
    for st in (depuis(i), depuis(i, version=avant)):
        assert (st["trails"]["v5"]["at"], st["trails"]["v5"]["p"][1::2]) == (3, [4]), st
    effacee = depuis(i, version=avant)["calls"][0]
    assert 0 < effacee["t"] <= st["trails"]["v5"]["p"][0], (effacee, st)     # l'instant d'où son temps repart : avant l'écriture qui suit
    arrete(i)


def test_un_graphe_efface_repart_de_rien(lance):
    """Le programme oublie les écritures que chaque variable tracée a gardées ; l'ordre dit à la page le rang où les suivantes
    commencent, et l'instant : ses numéros et son temps repartent de zéro. Une page qui arrive ensuite n'a que les
    suivantes. Une variable jamais écrite n'a rien à oublier."""
    verifie_effacer(lance)


# ----------------------------------------------------------------------------------------------------------------------
# La fenêtre
# ----------------------------------------------------------------------------------------------------------------------

def verifie_fermer(lance):
    i = lance("--stop=v4", env=VITE)
    i.ordonne("ferme")
    i.attend(lambda p: p.dernier.get("closing") is True)
    assert i.fini is False and i.tourne(0.5), i.sorties                    # la page est encore là : le diagramme continue
    i.au_revoir()
    assert i.sortie() == 0, (i.sorties, i.erreurs)
    assert i.sorties[-1] == "banc : fin", i.sorties


def test_fermer_la_fenetre(lance):
    """« Fermer la fenêtre » dit à la page de s'en aller. Quand elle est partie, le programme finit comme si l'utilisateur
    l'avait fermée : la commande d'arrêt passe à vrai, le diagramme sort de sa boucle, et le programme rend la main."""
    verifie_fermer(lance)


def verifie_fermer_sourd(lance):
    i = lance("--sourd", "--ordres=ferme", env=VITE)
    i.attend(lambda p: p.dernier.get("closing") is True)
    i.au_revoir()
    assert i.sortie(5) == 0, (i.sorties, i.erreurs)
    assert "banc : fin" not in i.sorties, i.sorties


def test_fermer_quand_rien_ne_l_attend(lance):
    """Un diagramme sans commande d'arrêt ni structure qui attende « fenêtre fermée » : le programme s'arrête là, comme quand
    l'utilisateur ferme une telle fenêtre."""
    verifie_fermer_sourd(lance)


def verifie_fermer_page_qui_reste(lance):
    i = lance("--stop=v4", env=VITE)
    debut = time.time()
    i.ordonne("ferme")
    i.attend(lambda p: p.dernier.get("done") is True)                     # elle lit toujours l'état : elle est là, et le programme n'y peut rien
    assert 4.5 < time.time() - debut < 9 and i.sorties[-1] == "banc : fin", (time.time() - debut, i.sorties)
    assert i.sortie() == 0, (i.sorties, i.erreurs)


def test_une_page_ouverte_a_la_main_ne_retient_pas_le_programme(lance):
    """L'adresse du programme ouverte dans un onglet : le navigateur ne laisse pas la page se fermer. Au bout de cinq
    secondes, la fenêtre est tenue pour fermée, et le programme finit de même."""
    verifie_fermer_page_qui_reste(lance)


@posix
def verifie_fermer_de_force(lance, d):
    env = env_navigateur(d, duree="3600", **HANDOFF)
    i = lance("--stop=v4", env=env, bonjour=False, adresse=False)
    i.adresse(arguments(d)[0][len("--app="):])
    assert i.bonjour() == (200, {"ok": True})
    i.ordonne("devant")                                                   # ailleurs que sous Windows : sans effet, et sans erreur
    debut = time.time()
    i.ordonne("ferme")
    assert i.sortie(20) == 0, (i.sorties, i.erreurs)
    assert 2.5 < time.time() - debut < 4.9, i.sorties                      # la page n'est pas partie : son navigateur est arrêté au bout de trois secondes
    assert not vivant(pid_du_navigateur(d)) and i.sorties[-1] == "banc : fin", i.sorties


@posix
def test_une_page_qui_ne_part_pas_est_fermee(lance, tmp_path):
    """La page devait s'en aller, et ne l'a pas fait : le navigateur que le programme a lancé est arrêté au bout de trois
    secondes, et le programme finit de même."""
    verifie_fermer_de_force(lance, tmp_path)


def verifie_labo(banc, face, *options, attendu):
    face.mkdir()
    (face / "init.json").write_text(json.dumps({"token": JETON, "values": {}, "latched": []}), encoding="utf-8")
    r = subprocess.run([banc, f"--filaire-face={face}", "--ordres=devant;clavier v3;ferme", *options], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
    assert r.returncode == 0 and r.stdout.splitlines() == attendu, (r.returncode, r.stdout, r.stderr)
    final = json.loads((face / "final.json").read_text(encoding="utf-8"))
    assert final["done"] is True and final["code"] == 0 and final["values"]["v3"] == 2.5, final


def test_depuis_la_face_avant_de_l_editeur(banc, tmp_path):
    """La face-avant d'un VI exécuté dans l'éditeur n'a pas de fenêtre à elle : la mettre au premier plan ne fait rien, la
    fermer finit le programme, qui laisse à l'éditeur ses dernières valeurs — que le diagramme sorte de lui-même de sa
    boucle, ou que rien n'attende."""
    faits = ["banc : départ", "fait devant", "fait clavier v3", "fait ferme"]
    verifie_labo(banc, tmp_path / "ecoute", attendu=[*faits, "banc : fin"])
    verifie_labo(banc, tmp_path / "sourd", "--sourd", attendu=faits)


def test_sans_fenetre(banc):
    """Un programme qui n'ouvre aucune fenêtre appelle ces méthodes sans rien faire, et finit de lui-même. Une commande y
    reprend sa valeur initiale : c'est le programme qui la tient."""
    ordres = ["clavier v3", "ligne #a 3", "efface v5 v5", "remet v3", "devant", "ferme"]
    r = subprocess.run([banc, "--sans-fenetre", "--ordres=" + ";".join(ordres)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stderr == "", (r.returncode, r.stderr)
    assert r.stdout.splitlines() == ["banc : départ", *["fait " + o for o in ordres], "banc : fin"], r.stdout


def verifie_fils(lance, combien=2000):
    i = lance(env=VITE)
    i.etat()
    i.ordonne(f"mele v3 {combien}")
    # Deux ordres en restent, chacun le dernier de son espèce ; celui de la ligne est le dernier d'une des deux tâches qui la montrent.
    vus = {o["do"]: o for o in donnes(i)}
    assert set(vus) == {"focus", "scroll"} and vus["scroll"]["line"] in (combien - 1, 3 * combien - 1), vus
    arrete(i)


def test_plusieurs_fils_donnent_des_ordres(lance):
    """Quatre tâches ordonnent à la fois au même élément : rien ne se perd ni ne se mélange, et il n'en reste que deux, le
    dernier de chaque méthode."""
    verifie_fils(lance)


# ----------------------------------------------------------------------------------------------------------------------
# Des fautes posées dans la source, que ces essais doivent voir
# ----------------------------------------------------------------------------------------------------------------------

FAUTES = [
    ("panel_transport.h", "un ordre se refait à chaque page", "        const std::uint64_t from = since == 0 ? given_ : since;\n", "        const std::uint64_t from = since;\n",
     verifie_une_fois),
    ("panel_transport.h", "un ordre repart à chaque état", "            if (order.version > from && order.version <= upto) out.push_back(order);\n",
     "            if (order.version <= upto) out.push_back(order);\n", verifie_une_fois),
    ("panel_transport.h", "un ordre d'avant la page est perdu", "        const std::uint64_t from = since == 0 ? given_ : since;\n",
     "        const std::uint64_t from = since == 0 ? upto : since;\n", verifie_page_en_retard),
    ("panel_transport.h", "le même ordre s'ajoute à celui d'avant", "            all_.erase(all_.begin() + static_cast<std::ptrdiff_t>(k));\n", "", verifie_dernier),
    ("panel_transport.h", "un ordre en remplace un autre, d'une autre méthode", "            if (all_[k].id != order.id || all_[k].method != order.method) continue;\n",
     "            if (all_[k].id != order.id) continue;\n", verifie_dernier),
    ("panel_transport.h", "un ordre en remplace un autre, d'un autre élément", "            if (all_[k].id != order.id || all_[k].method != order.method) continue;\n",
     "            if (all_[k].method != order.method) continue;\n", verifie_dernier),
    ("panel_transport.cpp", "un ordre ne prend pas de version", "    order.version = ++r.version;\n", "    order.version = r.version;\n", verifie_seul),
    ("panel_transport.cpp", "seule la première variable reprend sa valeur",
     "        if (std::find(ids.begin(), ids.end(), slot->id) != ids.end()) slot->reset();\n", "        if (!ids.empty() && slot->id == ids.back()) slot->reset();\n", verifie_remettre),
    ("fl_panel.h", "la valeur initiale n'est pas gardée", "    void reset() override { *this = initial_; }\n", "    void reset() override { *this = T(); }\n", verifie_remettre),
    ("fl_panel.h", "le graphe effacé garde ses écritures", "        first_ = 0;\n        count_ = 0;\n        return total_;\n", "        return total_;\n", verifie_effacer),
    ("fl_panel.h", "le rang de la suite repart de zéro", "        count_ = 0;\n        return total_;\n", "        count_ = 0;\n        return 0;\n", verifie_effacer),
    ("panel_transport.cpp", "l'instant de l'effacement n'est pas dit", "\"},\\\"t\\\":\" + numberText(elapsed()));\n", "\"},\\\"t\\\":0\");\n", verifie_effacer),
    ("fl_panel.h", "une ligne d'avant la première passe telle quelle", "std::to_string(line < 0 ? -1 : line)", "std::to_string(line)", verifie_une_fois),
    ("panel_transport.cpp", "la page n'apprend pas qu'elle doit s'en aller", "    if (r.ihm) {\n        r.closingAt = nowMs();\n        ++r.version;   // la page le lit, et se ferme ; watchWindow fait le reste\n",
     "    if (r.ihm) {\n        r.closing = false;\n", verifie_fermer),
    ("panel_transport.cpp", "le programme s'arrête sans laisser finir son diagramme", "        if (r.done || endsByItself(r)) return;   // le diagramme a fini : closeIhm rend la main\n",
     "        if (r.done) return;\n", verifie_fermer),
    ("panel_transport.cpp", "le programme que rien n'arrête tourne toujours", "    if (!pressed) return false;\n    const Clock::time_point until",
     "    const Clock::time_point until", verifie_fermer_sourd),
    ("panel_transport.cpp", "une page ouverte à la main retient le programme", "            if (!windowClosed(r) && waited <= 5000) continue;\n",
     "            if (!windowClosed(r)) continue;\n", verifie_fermer_page_qui_reste),
]


@pytest.mark.parametrize("fichier,nom,ancre,remplace,verification", FAUTES, ids=[f[1] for f in FAUTES])
def test_les_essais_voient_les_fautes(tmp_path, lance, fichier, nom, ancre, remplace, verification):
    """Chaque faute change un texte du runtime, qui s'y trouve exactement une fois ; la vérification nommée doit la voir."""
    with open(os.path.join(RESOURCES, fichier), encoding="utf-8") as f:
        source = f.read()
    assert source.count(ancre) == 1, (nom, source.count(ancre))
    d = tmp_path / "src"
    d.mkdir()
    for f in os.listdir(RESOURCES):
        if f.endswith((".h", ".cpp")):
            shutil.copyfile(os.path.join(RESOURCES, f), d / f)
    (d / fichier).write_text(source.replace(ancre, remplace), encoding="utf-8")
    mutant = compile_(tmp_path, "mutant", "-O0", racine=str(d))

    def lanceur(*args, **k):
        return lance(*args, exe=mutant, **k)

    with pytest.raises((AssertionError, OSError, ValueError, KeyError, pytest.fail.Exception)):
        verification(lanceur)


def test_sous_asan_et_ubsan(banc_asan, tmp_path):
    """Les mêmes scénarios, le banc compilé avec ASan et UBSan : aucune erreur de mémoire ni comportement indéfini, dans les
    ordres comme dans les fils qui les donnent et le serveur qui les lit."""
    lances = []

    def lanceur(*args, **k):
        lances.append(Page(banc_asan, *args, **k))
        return lances[-1]

    try:
        for verification in (verifie_une_fois, verifie_page_en_retard, verifie_seul, verifie_dernier, verifie_apres_les_valeurs, verifie_remettre, verifie_effacer, verifie_fermer, verifie_fermer_sourd):
            verification(lanceur)
        verifie_fils(lanceur, combien=400)
        verifie_labo(banc_asan, tmp_path / "sourd", "--sourd", attendu=["banc : départ", "fait devant", "fait clavier v3", "fait ferme"])
    finally:
        for i in lances:
            i.tue()
    for i in lances:
        assert not [x for x in i.erreurs if "Sanitizer" in x or "runtime error" in x], i.erreurs
