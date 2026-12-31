"""Les bibliothèques (DLL) d'un projet, de bout en bout (0.49) : une bibliothèque partagée compilée pour l'essai
(tests/dll_essai/mesure.c), déclarée dans le dossier dll/ d'un projet avec son en-tête (tests/dll_essai/mesure.h), et des
VI qui appellent ses fonctions. Sous Linux, la même source que sous Windows charge la DLL (dlopen au lieu de
LoadLibrary) : les conversions, les tampons, les structures, les adresses, les contrôles et les erreurs s'exécutent pour
de vrai. La branche Windows du chargement s'exécute contre un faux Windows, dans tests/test_dll_transport.py.

    python3 -m pytest tests/test_dll.py
"""
import json
import os
import shutil
import subprocess

import pytest

from harness import ROOT, Server
from test_arrays import strict
from test_core import cli, make_project, node
from test_options_projet import regle
from test_web import Plan, essai, lance, valeurs

ESSAI = os.path.join(ROOT, "tests", "dll_essai")


@pytest.fixture(scope="module")
def so(tmp_path_factory):
    """La bibliothèque d'essai, compilée une fois."""
    out = str(tmp_path_factory.mktemp("dll") / "libmesure.so")
    subprocess.run(["gcc", "-shared", "-fPIC", "-O1", "-o", out, os.path.join(ESSAI, "mesure.c")], check=True, capture_output=True, timeout=120)
    return out


def projet(root, plan, so, fonctions, name="P", copier=True, linux="libmesure.so", extra=""):
    """Un projet dont le VI Main est ce plan, et sa bibliothèque « mesure » : ces fonctions cochées (des noms, ou des
    objets avec leurs réglages)."""
    d = make_project(str(root), {"Main": plan.vi()}, name=name)
    dll = os.path.join(d, "dll")
    os.makedirs(dll, exist_ok=True)
    with open(os.path.join(ESSAI, "mesure.h"), encoding="utf-8") as f:
        header = f.read()
    with open(os.path.join(dll, "mesure.h"), "w", encoding="utf-8") as f:
        f.write(header + extra)
    shutil.copy(so, os.path.join(dll, "libmesure.so"))
    definition = {"format": 1, "file": {"windows": "mesure.dll", "linux": linux}, "header": "mesure.h", "copy": copier,
                  "functions": [f if isinstance(f, dict) else {"name": f} for f in fonctions]}
    with open(os.path.join(dll, "mesure.json"), "w", encoding="utf-8") as f:
        json.dump(definition, f, ensure_ascii=False, indent=1)
    return d


def k_array(p, typ, values):
    return (p.pose(node(p.suivant(), f"const.{typ}_array", 0, 0, value=values)), "out")


# --- les appels -------------------------------------------------------------------------------------------------------

def appels():
    """Un diagramme qui appelle les fonctions de la bibliothèque d'essai : le plan, ces fonctions, et ce qu'il affiche."""
    p = Plan()
    p.sortie("somme", (p.bloc("dll.mesure.add", a=2, b=3), "result"))
    p.sortie("moyenne", (p.bloc("dll.mesure.mean", v=k_array(p, "f64", [1, 2, 3, 4])), "result"))
    f = p.bloc("dll.mesure.fill", n=4)
    p.sortie("rempli", (f, "out_out"))
    p.sortie("n rempli", (f, "result"))
    t = p.bloc("dll.mesure.get_text", bufferSize=64)
    p.sortie("texte", (t, "buf_out"))
    p.sortie("long texte", (t, "result"))
    p.sortie("texte court", (p.bloc("dll.mesure.get_text", bufferSize=5), "buf_out"))
    p.sortie("longueur", (p.bloc("dll.mesure.text_len", s="héllo"), "result"))
    mp = p.bloc("dll.mesure.make_point", x=5, y=2.5)
    p.sortie("point fait", (mp, "result"))
    mv = p.bloc("dll.mesure.move", p=(mp, "result"), dx=10)
    p.sortie("point bougé", (mv, "p_out"))
    p.sortie("x bougé", (mv, "result"))
    ctx = p.bloc("dll.mesure.open_ctx", v=42)
    p.sortie("ctx", (p.bloc("dll.mesure.ctx_value", c=(ctx, "result")), "result"))
    p.bloc("dll.mesure.close_ctx", c=(ctx, "result"))
    d = p.bloc("dll.mesure.divide", a=17, b=5)
    p.sortie("q", (d, "q_out"))
    p.sortie("r", (d, "r_out"))
    p.sortie("version", (p.bloc("dll.mesure.version"), "result"))
    p.sortie("pair", (p.bloc("dll.mesure.is_even", v=4), "result"))
    p.sortie("impair", (p.bloc("dll.mesure.is_even", v=7), "result"))
    p.sortie("wlen", (p.bloc("dll.mesure.wlen", s="été ✓"), "result"))
    p.sortie("octets", (p.bloc("dll.mesure.bytes_sum", data=k_array(p, "i32", [1, 2, 3, 250])), "result"))
    m = (p.pose(node(p.suivant(), "enum", 0, 0, type="Mode", value="MODE_A")), "out")
    nm = p.bloc("dll.mesure.next_mode", m=m)
    p.sortie("mode suivant", (nm, "result"))
    p.sortie("valeur du mode", (p.bloc("dll.mesure.mode_value", m=(nm, "result")), "result"))
    pk = p.bloc("bundle", {"type": "Packed", "items": ["a", "b"]}, a=3, b=40)
    p.sortie("somme packed", (p.bloc("dll.mesure.packed_sum", p=(pk, "out")), "result"))
    p.sortie("taille packed", (p.bloc("dll.mesure.packed_size"), "result"))
    fns = ["add", "mean", "fill", "get_text", "text_len", "move", "make_point", "open_ctx", "ctx_value", "close_ctx", "divide", "version",
           "is_even", "wlen", "bytes_sum", "mode_value", "next_mode", "packed_size", "packed_sum"]
    return p, fns, {
        "somme": "5", "moyenne": "2.5", "rempli": "[0, 1.5, 3, 4.5]", "n rempli": "4", "texte": "Bonjour été", "long texte": "13",
        "texte court": "Bonj", "longueur": "6", "point fait": '{x: 5, y: 2.5, name: "pt", data: [0, 7, 0, 0]}',
        "point bougé": '{x: 15, y: 5, name: "pt!", data: [1, 7, 0, 0]}', "x bougé": "15", "ctx": "42", "q": "3", "r": "2",
        "version": "mesure 1.2", "pair": "true", "impair": "false", "wlen": "5", "octets": "256", "mode suivant": "MODE_B",
        "valeur du mode": "40", "somme packed": "43", "taille packed": "5",
    }


def test_les_appels(tmp_path, so):
    """Les fonctions d'office, telles que l'en-tête les déclare : nombres, tableau d'entrée dont la taille se calcule,
    tableau et chaîne de sortie dont la taille est un autre paramètre (et coupée s'il le faut), chaîne d'entrée en UTF-8,
    struct rendue et struct passée par adresse (une entrée et une sortie), une adresse qui passe d'un appel à l'autre,
    des sorties par pointeur, une chaîne rendue, BOOL devenu un booléen, une chaîne large, des octets, une énumération,
    une struct alignée sur un octet."""
    p, fns, attendu = appels()
    dossier = projet(tmp_path, p, so, fns)
    lignes, _ = lance(dossier)
    assert valeurs(lignes) == attendu
    # La DLL est copiée à côté de l'exécutable ; le code généré passe les contrôles stricts.
    assert os.path.isfile(os.path.join(dossier, "build", "bin", "libmesure.so"))
    strict(dossier)
    with open(os.path.join(dossier, "build", "gen", "fl_dll_mesure.h"), encoding="utf-8") as f:
        h = f.read()
    assert "#pragma pack(push, 1)\nstruct C_Packed {\n    char a;\n    int b;\n};\n#pragma pack(pop)" in h
    assert "using fn_t = int (*)(int, int);" in h
    assert 'static flrt::dll::Library lib("mesure", FLRT_DLL_FILE("mesure.dll", "libmesure.so", ""));' in h


def test_les_reglages(tmp_path, so):
    """Ce que l'en-tête ne dit pas, les réglages le disent : un tableau de sortie de la taille d'une entrée, et le nombre
    d'éléments calculé ; une chaîne d'entrée et de sortie ; des tableaux de clusters, en entrée et en sortie ; un tampon de
    caractères larges ; une adresse rendue par un pointeur de pointeur ; un BOOL* d'entrée et de sortie ; un pointeur de
    fonction passé comme une adresse (0 : aucune) ; un résultat lu comme un booléen ; le codage ANSI, qui hors de Windows
    est l'UTF-8."""
    p = Plan()
    s = p.bloc("dll.mesure.scale", **{"in": k_array(p, "f64", [1, 2, 3]), "k": 2.5})
    p.sortie("multiplié", (s, "out_out"))
    p.sortie("n multiplié", (s, "result"))
    u = p.bloc("dll.mesure.to_upper", text="été en mars")
    p.sortie("majuscules", (u, "text_out"))
    pts = p.bloc("dll.mesure.fill_points", count=3)
    p.sortie("points", (pts, "points_out"))
    p.sortie("somme des x", (p.bloc("dll.mesure.sum_points", points=(pts, "points_out")), "result"))
    w = p.bloc("dll.mesure.wide_name", cch=32)
    p.sortie("large", (w, "buffer_out"))
    w2 = p.bloc("dll.mesure.wide_name", cch=3)
    p.sortie("large court", (w2, "buffer_out"))
    ho = p.bloc("dll.mesure.handle_out")
    p.sortie("lu par l'adresse", (p.bloc("dll.mesure.read_handle", h=(ho, "out_out")), "result"))
    fl = p.bloc("dll.mesure.set_flag", flag=True)
    p.sortie("drapeau", (fl, "flag_out"))
    p.sortie("ancien drapeau", (fl, "result"))
    p.sortie("sans rappel", (p.bloc("dll.mesure.callback_user", cb=0, v=5), "result"))
    p.sortie("ajouté bool", (p.bloc("dll.mesure.add", a=2, b=-2), "result"))
    fns = [
        {"name": "scale", "params": {"out": {"as": "array", "size": "len:in"}, "count": {"auto": "len:in"}}},
        {"name": "to_upper", "params": {"text": {"dir": "inout", "size": "64", "encoding": "ansi"}, "textSize": {"auto": "size:text"}}},
        {"name": "fill_points", "params": {"points": {"as": "array", "dir": "out", "size": "count"}}},
        {"name": "sum_points", "params": {"points": {"as": "array"}}},
        "wide_name", "handle_out", "read_handle",
        {"name": "set_flag", "params": {"flag": {"dir": "inout"}}},
        "callback_user",
        {"name": "add", "result": "bool"},
    ]
    lignes, _ = lance(projet(tmp_path, p, so, fns))
    v = valeurs(lignes)
    assert v["multiplié"] == "[2.5, 5, 7.5]" and v["n multiplié"] == "3"
    assert v["majuscules"] == "éTé EN MARS"   # les octets de « é » ne sont pas des lettres ASCII : ils restent
    assert v["points"] == '[{x: 1, y: 0, name: "p", data: [0, 0, 0, 0]}, {x: 2, y: 0.5, name: "p", data: [0, 0, 0, 0]}, {x: 3, y: 1, name: "p", data: [0, 0, 0, 0]}]'
    assert v["somme des x"] == "6"
    assert v["large"] == "été ✓" and v["large court"] == "ét"
    assert v["lu par l'adresse"] == "9"
    assert v["drapeau"] == "false" and v["ancien drapeau"] == "1"
    assert v["sans rappel"] == "-5"
    assert v["ajouté bool"] == "false"


def test_les_erreurs(tmp_path, so):
    """Erreur −14 : une bibliothèque introuvable, une fonction que la DLL n'exporte pas, une taille de tampon négative.
    Un résultat qui dit l'échec, selon le contrôle choisi : non nul, négatif (l'erreur porte le résultat), nul ou une
    adresse nulle (l'erreur porte le code d'erreur du système et son texte)."""
    cas = []

    def un(attendu_code, attendu, construit):
        plan = Plan(f"p{len(cas)}_")
        construit(plan)
        cas.append((str(attendu_code), attendu, essai(len(cas) + 1, plan)))

    un(-14, "la bibliothèque « absente » (libabsente.so) ne se charge pas : introuvable : ni à côté du programme, ni dans les dossiers des bibliothèques du système",
       lambda q: q.bloc("dll.absente.f1", x=1))
    un(-14, "la fonction « ghost » n'est pas dans la bibliothèque « mesure » (§) : la DLL n'exporte aucune fonction de ce nom",
       lambda q: q.bloc("dll.mesure.ghost"))
    un(-1, "« divide » (bibliothèque « mesure ») a échoué : elle rend -1", lambda q: q.bloc("dll.mesure.divide", a=1, b=0))
    un(-1, "« add » (bibliothèque « mesure ») a échoué : elle rend -1", lambda q: q.bloc("dll.mesure.add", a=1, b=-2))
    un(2, "« fails_zero » (bibliothèque « mesure ») a échoué : No such file or directory (erreur 2)", lambda q: q.bloc("dll.mesure.fails_zero", v=0))
    un(13, "« null_or » (bibliothèque « mesure ») a échoué : Permission denied (erreur 13)", lambda q: q.bloc("dll.mesure.null_or", v=0))
    un(-14, "la taille « n » vaut -5 : un tampon de 0 à 268435456 éléments est attendu", lambda q: q.bloc("dll.mesure.fill", n=-5))
    plan = Plan()
    plan.sortie("vaut 7", (plan.bloc("dll.mesure.fails_zero", v=7), "result"))
    nodes, wires, variables = plan.vi()
    d = make_project(str(tmp_path), {"Main": (nodes + [c[2] for c in cas], wires, variables)}, name="P")
    dll = os.path.join(d, "dll")
    os.makedirs(dll)
    with open(os.path.join(ESSAI, "mesure.h"), encoding="utf-8") as f:
        (open(os.path.join(dll, "mesure.h"), "w", encoding="utf-8")).write(f.read() + "int ghost(void);\n")
    shutil.copy(so, os.path.join(dll, "libmesure.so"))
    json.dump({"format": 1, "file": {"windows": "mesure.dll", "linux": "libmesure.so"}, "header": "mesure.h", "functions": [
        {"name": "divide", "check": "nonzero"}, {"name": "add", "check": "negative"}, {"name": "fails_zero", "check": "zero"},
        {"name": "null_or", "check": "null"}, "ghost", {"name": "fill", "params": {"out": {"size": "n"}}}]},
        open(os.path.join(dll, "mesure.json"), "w", encoding="utf-8"))
    with open(os.path.join(dll, "absente.h"), "w", encoding="utf-8") as f:
        f.write("int f1(int x);\n")
    json.dump({"format": 1, "file": {"windows": "absente.dll", "linux": "libabsente.so"}, "functions": ["f1"]},
              open(os.path.join(dll, "absente.json"), "w", encoding="utf-8"))
    lignes, out = lance(d)
    chemin = os.path.join(d, "build", "bin", "libmesure.so")
    for code, attendu, _ in cas:
        attendu = attendu.replace("§", chemin)
        assert code in lignes, (code, out)
        assert attendu in lignes, (attendu, out)
    assert valeurs(lignes)["vaut 7"] == "7"


def test_charger_et_decharger(tmp_path, so):
    """La bibliothèque se charge au premier appel, ou par « Charger », depuis un chemin choisi pendant l'exécution ;
    « Décharger » la libère, et l'appel suivant la recharge. Sans copie à côté du programme, elle ne se trouve pas d'office
    (l'erreur le dit), mais son chemin la charge. Sans fichier pour ce système, l'erreur le dit aussi."""
    p = Plan()
    p.sortie("avant", (p.bloc("dlllib.mesure.loaded"), "out"))
    autre = os.path.join(str(tmp_path), "ailleurs", "libmesure.so")
    os.makedirs(os.path.dirname(autre))
    shutil.copy(so, autre)
    p.sortie("chargée de", (p.bloc("dlllib.mesure.load", path=autre), "out"))
    p.sortie("pendant", (p.bloc("dlllib.mesure.loaded"), "out"))
    p.sortie("somme", (p.bloc("dll.mesure.add", a=1, b=1), "result"))
    p.sortie("déchargée", (p.bloc("dlllib.mesure.unload"), "out"))
    p.sortie("après", (p.bloc("dlllib.mesure.loaded"), "out"))
    p.sortie("encore", (p.bloc("dlllib.mesure.unload"), "out"))
    lignes, _ = lance(projet(tmp_path / "a", p, so, ["add"], copier=False))
    v = valeurs(lignes)
    assert v == {"avant": "false", "chargée de": autre, "pendant": "true", "somme": "2", "déchargée": "true", "après": "false", "encore": "false"}

    # Sans copie, et sans chemin : introuvable. Sans fichier pour Linux : dit aussi.
    cas = []
    for k, construit in enumerate([lambda q: q.bloc("dll.mesure.add", a=1, b=1)]):
        plan = Plan(f"p{k}_")
        construit(plan)
        cas.append(essai(k + 1, plan))
    d = projet(tmp_path / "b", Plan(), so, ["add"], copier=False)
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        vi = json.load(f)
    vi["diagram"]["nodes"] += cas
    with open(os.path.join(d, "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump(vi, f, ensure_ascii=False)
    lignes, _ = lance(d)
    assert "la bibliothèque « mesure » (libmesure.so) ne se charge pas : introuvable : ni à côté du programme, ni dans les dossiers des bibliothèques du système" in lignes
    assert not os.path.exists(os.path.join(d, "build", "bin", "libmesure.so"))
    d2 = projet(tmp_path / "c", Plan(), so, ["add"], linux="")
    with open(os.path.join(d2, "Main.vi.json"), encoding="utf-8") as f:
        vi = json.load(f)
    vi["diagram"]["nodes"] += cas
    with open(os.path.join(d2, "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump(vi, f, ensure_ascii=False)
    lignes, _ = lance(d2)
    assert "la bibliothèque « mesure » n'a pas de fichier pour Linux : donnez-le sur sa page" in lignes


def test_ce_que_l_analyse_dit(tmp_path, so):
    """Un bloc d'une fonction qui n'est plus cochée, ou d'une bibliothèque qui n'existe plus ; une fonction cochée que la
    traduction refuse (arguments variables) n'a pas de bloc, et le dit ; une struct dont le nom est pris par un type du
    projet ne devient pas un cluster, et les fonctions qui la passent par valeur non plus."""
    p = Plan()
    p.bloc("dll.mesure.mean", v=k_array(p, "f64", [1]))
    p.bloc("dll.inconnue.f")
    p.bloc("dll.mesure.printf_like", fmt="x")
    d = projet(tmp_path, p, so, ["add", "printf_like", "make_point"])
    with open(os.path.join(d, "types.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "types": [{"id": "t1", "kind": "cluster", "name": "Point", "fields": [{"id": "a", "name": "a", "type": "f64"}]}]}, f)
    code, out = cli("check", d)
    assert code == 1
    assert "La fonction « mean » de la bibliothèque « mesure » n'est pas un bloc : cochez-la sur la page de la bibliothèque" in out
    assert "Le projet n'a pas de bibliothèque « inconnue » : ce bloc appelait l'une de ses fonctions." in out
    assert "La fonction « printf_like » de la bibliothèque « mesure » ne devient pas un bloc : les arguments variables (« ... ») ne sont pas pris en charge." in out
    with Server(workspace=str(tmp_path)) as srv:
        st, lib = srv.get("/api/library?project=P&name=mesure")
        assert st == 200, lib
        fns = {f["name"]: f for f in lib["functions"]}
        assert fns["printf_like"]["enabled"] and not fns["printf_like"]["ok"]
        assert fns["printf_like"]["why"] == "les arguments variables (« ... ») ne sont pas pris en charge"
        assert fns["make_point"]["why"] == "le résultat : la struct « Point » ne se traduit pas : un type du projet porte déjà le nom « Point »"
        assert fns["add"]["ok"] and fns["add"]["enabled"]
        assert not fns["mean"]["enabled"] and fns["mean"]["ok"]


def test_l_api_de_la_page(tmp_path, so):
    """Ce que la page d'une bibliothèque demande au serveur : la créer (un en-tête qui dit quoi y mettre), la lire (ses
    fonctions, leurs réglages en vigueur et ceux qu'on peut choisir, les types créés, les remarques sur l'en-tête), essayer
    une définition sans l'écrire, l'enregistrer (remise en forme), la supprimer (vers la corbeille). L'état du projet la
    montre ; ses types ne s'écrivent jamais dans types.json, et un type du projet ne prend pas leur nom."""
    make_project(str(tmp_path), {"Main": Plan().vi()}, name="P")
    with Server(workspace=str(tmp_path)) as srv:
        st, r = srv.post("/api/library/create", {"project": "P", "name": "mesure", "file": "mesure.dll"})
        assert st == 200, r
        st, r = srv.post("/api/library/create", {"project": "P", "name": "Mesure", "file": "x.dll"})
        assert st == 400 and "déjà une bibliothèque" in r["error"]
        st, r = srv.post("/api/library/create", {"project": "P", "name": "é", "file": "x.dll"})
        assert st == 400 and "ne convient pas" in r["error"]
        st, r = srv.post("/api/library/create", {"project": "P", "name": "a-b", "file": "x.dll"})
        assert st == 200, r
        st, r = srv.post("/api/library/create", {"project": "P", "name": "a_b", "file": "x.dll"})
        assert st == 400 and r["error"] == "Le projet a déjà une bibliothèque « a-b », au même nom dans le code C++.", r
        st, r = srv.post("/api/library/delete", {"project": "P", "name": "a-b"})
        assert st == 200, r
        dll = tmp_path / "P" / "dll"
        assert (dll / "mesure.h").read_text(encoding="utf-8").startswith("/* mesure.h — l'en-tête de la bibliothèque « mesure ».")
        st, lib = srv.get("/api/library?project=P&name=mesure")
        assert lib["definition"]["file"] == {"windows": "mesure.dll", "linux": "libmesure.so"} and lib["functions"] == []
        with open(os.path.join(ESSAI, "mesure.h"), encoding="utf-8") as f:
            header = f.read()
        definition = dict(lib["definition"], functions=[{"name": "add"}, {"name": "get_text", "params": {"buf": {"size": "128"}}}, {"name": "move"}])
        st, essai_ = srv.post("/api/library/check", {"project": "P", "name": "mesure", "definition": definition, "header": header})
        assert st == 200, essai_
        assert (dll / "mesure.json").read_text(encoding="utf-8").count('"functions": []') == 1   # rien d'écrit
        get_text = next(f for f in essai_["functions"] if f["name"] == "get_text")
        buf = get_text["params"][0]
        assert buf["options"] == {"as": "string", "dir": "out", "size": "128", "encoding": "utf8"}
        assert buf["asChoices"] == ["string", "array", "address"] and buf["dirChoices"] == ["out", "in", "inout"] and buf["sized"] and buf["encoded"]
        assert get_text["params"][1]["way"] == "value" and get_text["params"][1]["canAuto"]
        assert get_text["checkChoices"] == ["", "nonzero", "negative", "zero"]
        assert [t["name"] for t in essai_["types"]] == ["Point"]
        st, saved = srv.post("/api/library/save", {"project": "P", "name": "mesure", "definition": definition, "header": header})
        assert st == 200, saved
        assert json.loads((dll / "mesure.json").read_text(encoding="utf-8"))["functions"] == [
            {"name": "add"}, {"name": "get_text", "params": {"buf": {"size": "128"}}}, {"name": "move"}]
        st, state = srv.get("/api/state")
        p = next(x for x in state["projects"] if x["name"] == "P")
        assert p["libraries"] == [{"name": "mesure", "enabled": 3, "broken": 0, "headerFound": True, "errors": 0, "dllFound": False,
                                   "blocks": ["add", "get_text", "move"]}]
        assert [t["name"] for t in p["types"]] == ["Point"] and p["types"][0]["library"] == "mesure"
        st, blocks = srv.get("/api/blocks?project=P")
        ids = [b["id"] for b in blocks["blocks"] if b["id"].startswith("dll")]
        assert ids == ["dlllib.mesure.load", "dlllib.mesure.unload", "dlllib.mesure.loaded", "dll.mesure.add", "dll.mesure.get_text", "dll.mesure.move"]
        assert "Bibliothèques" in blocks["categories"]
        # types.json : le type de la bibliothèque, renvoyé par l'éditeur, est ignoré ; un type du projet ne prend pas son nom.
        st, r = srv.post("/api/project/types", {"project": "P", "types": p["types"] + [{"id": "t1", "kind": "cluster", "name": "Mesure", "fields": [{"id": "f", "name": "f", "type": "Point"}]}]})
        assert st == 200, r
        assert [t["name"] for t in json.loads((tmp_path / "P" / "types.json").read_text(encoding="utf-8"))["types"]] == ["Mesure"]
        st, r = srv.post("/api/project/types", {"project": "P", "types": [{"id": "t2", "kind": "cluster", "name": "Point", "fields": [{"id": "f", "name": "f", "type": "f64"}]}]})
        assert st == 400 and "est le nom d'un type de la bibliothèque « mesure »" in r["error"]
        # Un en-tête qui ne se lit pas : ses fautes, ligne par ligne.
        st, essai_ = srv.post("/api/library/check", {"project": "P", "name": "mesure", "definition": definition, "header": "int casse(int a,, int b);\nint add(int a, int b);\n"})
        assert [(d["line"], d["error"]) for d in essai_["diagnostics"]] == [(1, True)]
        # Supprimée : sa définition et son en-tête dans la corbeille.
        st, r = srv.post("/api/library/delete", {"project": "P", "name": "mesure"})
        assert st == 200, r
        assert not (dll / "mesure.json").exists() and not (dll / "mesure.h").exists()
        corbeille = os.listdir(tmp_path / ".corbeille")
        assert any(n.startswith("P - mesure (") and n.endswith(".json") for n in corbeille), corbeille


def test_l_architecture_du_projet(tmp_path, so):
    """Un type que l'en-tête choisit selon _WIN64 est celui de l'architecture du projet : dans le code généré, que ses options la
    disent ou la ligne de commande, et dans la page de la bibliothèque, enregistrée ou en cours de frappe."""
    p = Plan()
    p.pose(node(p.suivant(), "dll.mesure.etat", 0, 0))
    d = projet(tmp_path, p, so, ["etat"], extra="""
#ifdef _WIN64
typedef unsigned __int64 ETAT;
#else
typedef unsigned long ETAT;
#endif
int etat(ETAT* valeur);
""")

    def genere(*options):
        code_, out = cli("gen", d, *options)
        assert code_ == 0, out
        with open(os.path.join(d, "build", "gen", "fl_dll_mesure.h"), encoding="utf-8") as f:
            texte = f.read()
        assert "unsigned long" in texte, texte
        return "unsigned long long" in texte
    assert genere() and not genere("--bits", "32")
    regle(d, build={"bits": "32"})
    assert not genere() and genere("--bits", "64")
    with Server(workspace=str(tmp_path)) as srv:
        page = srv.get("/api/library?project=P&name=mesure")[1]
        with open(os.path.join(d, "dll", "mesure.h"), encoding="utf-8") as f:
            essai_ = {"project": "P", "name": "mesure", "definition": page["definition"], "header": f.read()}

        def broche(lib):
            return next(f for f in lib["functions"] if f["name"] == "etat")["params"][0]["type"]
        assert broche(page) == broche(srv.post("/api/library/check", essai_)[1]) == "u32"
        regle(d, build={})
        assert broche(srv.get("/api/library?project=P&name=mesure")[1]) == broche(srv.post("/api/library/check", essai_)[1]) == "u64"


def test_une_dll_d_une_autre_architecture(tmp_path, so):
    """Une DLL du projet faite pour une autre architecture que lui : la page des options le dit, avec l'architecture à prendre, et
    l'exécution aussi, avant l'erreur du programme."""
    p = Plan()
    p.sortie("somme", (p.bloc("dll.mesure.add", a=2, b=3), "result"))
    d = projet(tmp_path, p, so, ["add"])
    with open(so, "rb") as f:
        ici = "64 bits" if f.read(19)[18] == 0x3E else "ARM 64 bits"
    annonce = f"« libmesure.so » est en 32 bits, et « P » en {ici} : ils ne vont pas ensemble."
    with Server(workspace=str(tmp_path)) as srv:
        def notes():
            return srv.get("/api/project/options?project=P")[1]["notes"]
        assert notes() == []
        with open(os.path.join(d, "dll", "libmesure.so"), "r+b") as f:      # la même, dont l'en-tête se dit en 32 bits
            f.seek(18)
            f.write(b"\x03\x00")
        assert notes() == [{"key": "build.bits", "text": annonce, "bits": "32"}]
        # Si le projet ne la copie pas, il en prend une autre, que le système trouve : rien n'est dit de celle-ci.
        with open(os.path.join(d, "dll", "mesure.json"), encoding="utf-8") as f:
            definition = json.load(f)
        for copie in (False, True):
            with open(os.path.join(d, "dll", "mesure.json"), "w", encoding="utf-8") as f:
                json.dump({**definition, "copy": copie}, f, ensure_ascii=False, indent=1)
            assert len(notes()) == copie
    code_, out = cli("run", d)
    assert code_ != 0 and f"Attention : {annonce} Mettez le projet en 32 bits (« Architecture », dans ses options)." in out and "Erreur -14" in out, out


def test_cmake_du_code_genere(tmp_path, so):
    """Le CMakeLists.txt généré suffit à compiler sans l'outil : dll_transport.cpp dans ses sources, la bibliothèque du
    chargement (dlopen) hors de Windows, et la copie de la DLL à côté de l'exécutable."""
    if not shutil.which("cmake"):
        pytest.skip("cmake absent")
    p = Plan()
    p.sortie("somme", (p.bloc("dll.mesure.add", a=20, b=22), "result"))
    d = projet(tmp_path, p, so, ["add"])
    code, out = cli("gen", d)
    assert code == 0, out
    gen = os.path.join(d, "build", "gen")
    with open(os.path.join(gen, "CMakeLists.txt"), encoding="utf-8") as f:
        cm = f.read()
    assert "dll_transport.cpp" in cm and "${CMAKE_DL_LIBS}" in cm and "copy_if_different" in cm
    subprocess.run(["cmake", "-S", gen, "-B", os.path.join(gen, "out")], check=True, capture_output=True, timeout=300)
    subprocess.run(["cmake", "--build", os.path.join(gen, "out")], check=True, capture_output=True, timeout=600)
    assert os.path.isfile(os.path.join(gen, "out", "libmesure.so"))
    r = subprocess.run([os.path.join(gen, "out", "P")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and "somme = 42" in r.stdout, r.stdout + r.stderr
