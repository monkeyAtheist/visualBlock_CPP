"""Tests du serveur local : API du workspace, tâche de fond, et garde-fous (hôte, jeton, noms).

    python3 -m pytest tests/test_api.py
"""
import json
import os
import subprocess
import urllib.parse
import urllib.request

import pytest

from harness import ROOT, Server, ecrit, verifie_la_fermeture


@pytest.fixture()
def srv():
    with Server() as s:
        yield s


def vi(nodes, wires):
    return {"format": 1, "description": "", "diagram": {"nodes": nodes, "wires": wires}}


def test_etat_initial_et_exemples_installes(srv):
    code, st = srv.get("/api/state")
    assert code == 200
    assert st["version"] and st["platform"] in ("linux", "macos", "windows")
    assert [p["name"] for p in st["projects"]] == ["Demo", "DemoBibliotheque", "DemoBlocsCpp", "DemoBluetooth", "DemoBoucles", "DemoCadence", "DemoCadreWeb", "DemoCases", "DemoClasses", "DemoClusters", "DemoCode", "DemoDictionnaire", "DemoDll", "DemoEvenements", "DemoFaceAvant", "DemoFichiers", "DemoGatt", "DemoGenerique", "DemoGestes", "DemoGlobalesIHM", "DemoGraphes", "DemoHeritage", "DemoIHM", "DemoIHMTextuelle", "DemoImage", "DemoInstruments", "DemoJournal", "DemoJson", "DemoLiaisons", "DemoMethodes", "DemoOperateurs", "DemoParallele", "DemoPopups", "DemoProprietes", "DemoRappels", "DemoReglages", "DemoSequence", "DemoSon", "DemoSpecialisation", "DemoSsh", "DemoStatiques", "DemoSurcharge", "DemoSynchro", "DemoSysteme", "DemoTableauDeBord", "DemoTableaux", "DemoTaches", "DemoTextuel", "DemoTrames", "DemoVanne", "DemoVariables", "DemoVideo", "DemoVoies", "DemoVueBureau", "DemoVueDessinee", "DemoVueEcrans", "DemoVueFenetres", "DemoVueMenus", "DemoVueOnglets", "DemoVueTableur", "DemoVueWeb", "DemoWeb", "DemoWifi"]
    by_name = {p["name"]: p for p in st["projects"]}
    assert [g["name"] for g in by_name["DemoVariables"]["globals"]] == ["limite basse (V)", "limite haute (V)", "défauts"]
    assert [(g["name"], g.get("const")) for g in by_name["DemoSequence"]["globals"]] == [("tolérance basse (V)", True), ("tolérance haute (V)", True)]
    demo = st["projects"][0]
    assert demo["main"] == "Main" and demo["vis"] == ["Main", "Moyenne"]
    assert any(t["id"] == "gcc" for t in st["toolchains"])
    assert os.path.isfile(os.path.join(srv.workspace, "DemoBlocsCpp", "blocs", "geometry.cpp"))


def test_blocs_du_projet(srv):
    _, core = srv.get("/api/blocks?project=Demo")
    ids = {b["id"] for b in core["blocks"]}
    assert {"num.add", "cmp.select", "console.print", "const.string"} <= ids
    assert "geo.hypot" not in ids
    assert core["categories"][0] == "Constantes"
    _, perso = srv.get("/api/blocks?project=DemoBlocsCpp")
    assert "geo.hypot" in {b["id"] for b in perso["blocks"]}
    assert "Géométrie" in perso["categories"]
    # Les blocs de base, partagés entre les projets, viennent d'abord ; ceux d'un projet les suivent, pour lui seul.
    assert perso["blocks"][:len(core["blocks"])] == core["blocks"] and perso["classes"] == core["classes"] != []
    assert srv.get("/api/blocks?project=Demo")[1] == core


def test_le_catalogue_des_blocs_se_lit_une_fois(tmp_path):
    """L'éditeur demande l'état du workspace après chaque enregistrement, et l'outil charge pour cela chacun de ses projets :
    le catalogue des blocs de base, le même pour tous, ne se lit qu'une fois. Changé sur le disque (--dev), il est relu sans
    relancer l'outil ; ce qui l'empêche de se lire est dit, et ne dure pas."""
    source = open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8").read()
    os.makedirs(tmp_path / "resources")
    catalogue = str(tmp_path / "resources" / "core.blocks.json")
    ecrit(catalogue, source)
    with Server(dev=str(tmp_path)) as srv:
        ids = lambda: {b["id"] for b in srv.get("/api/blocks?project=Demo")[1]["blocks"]}
        assert "num.add" in ids() and "essai.relu" not in ids()
        change = json.loads(source)
        somme = next(b for b in change["blocks"] if b["id"] == "num.add")
        change["blocks"] += [{**somme, "id": "essai.relu", "name": "Relu"}, somme]
        ecrit(catalogue, change)
        assert "essai.relu" in ids()
        for projet in ("Demo", "DemoBoucles"):                    # ce qui y est écarté est dit à chaque projet, comme avant
            dit = [d["message"] for d in srv.post("/api/check", {"project": projet})[1]["diagnostics"]]
            assert "core.blocks.json : bloc « num.add » ignoré — identifiant déjà utilisé" in dit, dit
        ecrit(catalogue, source[:-20])
        code, refus = srv.get("/api/blocks?project=Demo")
        assert code != 200 and "core.blocks.json : " in refus["error"], refus
        ecrit(catalogue, source)
        assert "num.add" in ids() and "essai.relu" not in ids()

        # Ce que coûte un état, en temps de calcul de l'outil — celui que la machine passe à autre chose n'y compte pas. Un
        # catalogue changé avant un état y ajoute une lecture, et une seule : elle sert d'étalon. Les deux mesures alternent :
        # une machine qui ralentit les ralentit ensemble. Relu pour chaque projet, il coûterait une lecture de plus par projet,
        # changé ou non.
        def cout():
            def calcul():
                with open(f"/proc/{srv.proc.pid}/stat", encoding="utf-8") as f:
                    champs = f.read().rsplit(")", 1)[1].split()
                return (int(champs[11]) + int(champs[12])) / os.sysconf("SC_CLK_TCK")
            debut = calcul()
            assert len(srv.get("/api/state")[1]["projects"]) > 50
            return calcul() - debut
        etat = relu = 0
        for k in range(20):
            etat += cout()
            ecrit(catalogue, source + "\n" * (k + 1))
            relu += cout()
        assert etat < 40 * (relu - etat), f"un état : {etat * 50:.0f} ms ; une lecture du catalogue : {(relu - etat) * 50:.0f} ms"


def test_verification_avec_vi_non_enregistre(srv):
    _, res = srv.post("/api/check", {"project": "Demo", "overrides": {}})
    assert res["diagnostics"] == []
    assert res["vis"]["Moyenne"]["interface"]["inputs"][0] == {"id": "n1", "name": "a", "ident": "a", "type": "f64", "written": False}
    assert res["vis"]["Main"]["pins"]["n3.n6"] == "f64"            # sortie du sous-VI Moyenne
    assert res["vis"]["Main"]["pins"]["n13.out"] == "string"       # Sélectionner : type déduit des entrées

    # Version en cours d'édition de Moyenne : sortie déclarée entière -> l'interface vue par Main change.
    _, text = srv.get("/api/vi?project=Demo&vi=Moyenne")
    for v in text["variables"]:
        if v["scope"] == "out":
            v["type"] = "i32"
    _, res = srv.post("/api/check", {"project": "Demo", "overrides": {"Moyenne": text}})
    assert res["vis"]["Moyenne"]["interface"]["outputs"][0]["type"] == "i32"
    assert "n6.in" in res["vis"]["Moyenne"]["coerced"]
    assert res["vis"]["Main"]["pins"]["n3.n6"] == "i32"
    # Rien n'a été écrit sur disque.
    _, disk = srv.get("/api/vi?project=Demo&vi=Moyenne")
    assert [v["type"] for v in disk["variables"] if v["scope"] == "out"] == ["auto"]


def test_apercu_du_code(srv):
    _, res = srv.post("/api/codegen", {"project": "Demo", "vi": "Main", "overrides": {}})
    assert res["ok"] and [f["name"] for f in res["files"]] == ["vi_Main.h", "vi_Main.cpp", "main.cpp"]
    _, res = srv.post("/api/codegen", {"project": "Demo", "vi": "Moyenne", "overrides": {}})
    assert [f["name"] for f in res["files"]] == ["vi_Moyenne.h", "vi_Moyenne.cpp"]
    assert not os.path.exists(os.path.join(srv.workspace, "Demo", "build"))      # aperçu seulement
    broken = vi([{"id": "n1", "type": "num.add", "x": 0, "y": 0}], [])
    _, res = srv.post("/api/codegen", {"project": "Demo", "vi": "Moyenne", "overrides": {"Moyenne": broken}})
    assert res["ok"] is False and res["files"] == []


def test_cycle_de_vie_projet_et_vi(srv):
    assert srv.post("/api/project/create", {"name": "Nouveau"})[0] == 200
    assert srv.post("/api/project/create", {"name": "nouveau"})[0] == 400          # même nom à la casse près
    assert srv.post("/api/vi/create", {"project": "Nouveau", "vi": "Outil"})[0] == 200
    assert srv.post("/api/vi/create", {"project": "Nouveau", "vi": "outil"})[0] == 400

    data = vi([{"id": "n1", "type": "subvi", "x": 0, "y": 0, "props": {"vi": "Outil"}}], [])
    assert srv.post("/api/vi/save", {"project": "Nouveau", "vi": "Main", "data": data})[0] == 200
    with open(os.path.join(srv.workspace, "Nouveau", "Main.vi.json"), encoding="utf-8") as f:
        text = f.read()
    # Format stable : un nœud par ligne.
    assert '\n      {"id": "n1", "type": "subvi", "x": 0, "y": 0, "props": {"vi": "Outil"}}\n' in text

    assert srv.post("/api/vi/rename", {"project": "Nouveau", "vi": "Outil", "newName": "Outil 2"})[0] == 200
    _, main = srv.get("/api/vi?project=Nouveau&vi=Main")
    assert main["diagram"]["nodes"][0]["props"]["vi"] == "Outil 2"

    assert srv.post("/api/project/main", {"project": "Nouveau", "vi": "Outil 2"})[0] == 200
    _, st = srv.get("/api/state")
    assert next(p for p in st["projects"] if p["name"] == "Nouveau")["main"] == "Outil 2"
    assert srv.post("/api/vi/delete", {"project": "Nouveau", "vi": "Outil 2"})[0] == 200
    _, st = srv.get("/api/state")
    nouveau = next(p for p in st["projects"] if p["name"] == "Nouveau")
    assert nouveau["vis"] == ["Main"] and nouveau["main"] == ""                    # le VI principal supprimé n'est plus désigné
    assert srv.post("/api/vi/delete", {"project": "Nouveau", "vi": "Outil 2"})[0] == 400


def test_vi_invalide_refuse(srv):
    dup = vi([{"id": "n1", "type": "num.add", "x": 0, "y": 0}, {"id": "n1", "type": "num.add", "x": 0, "y": 0}], [])
    code, res = srv.post("/api/vi/save", {"project": "Demo", "vi": "Main", "data": dup})
    assert code == 400 and "en double" in res["error"]
    code, res = srv.request("POST", "/api/vi/save", None)
    assert code == 400


def test_compilation_et_execution(srv):
    code, res = srv.post("/api/build", {"project": "Demo", "run": True, "args": ["--x=1", "--y=2"]})
    assert code == 200 and res["ok"], res
    st, entries = srv.wait_job()
    assert st["ok"] and st["exitCode"] == 0 and st["phase"] == "done"
    out = "".join(e["t"] for e in entries if e["k"] == "out")
    assert out == "Moyenne = 1.5\nen dessous du seuil\nmoyenne = 1.5\n"
    kinds = [e["k"] for e in entries]
    assert kinds[0] == "info" and "cmd" in kinds and kinds.count("ok") == 2

    # Compilation seule, en mode débogage.
    code, res = srv.post("/api/build", {"project": "Demo", "run": False, "debug": True})
    st, entries = srv.wait_job()
    assert st["ok"]
    assert any(e["k"] == "cmd" and " -g " in e["t"] for e in entries)
    assert not any(e["k"] == "out" for e in entries)


def test_build_refuse_si_erreurs(srv):
    broken = vi([{"id": "n1", "type": "num.add", "x": 0, "y": 0}], [])
    srv.post("/api/vi/save", {"project": "Demo", "vi": "Moyenne", "data": broken})
    code, res = srv.post("/api/build", {"project": "Demo", "run": True})
    assert code == 200 and res["ok"] is False
    assert "Moyenne" in res["error"]
    assert any(d["severity"] == "error" for d in res["diagnostics"])
    _, st = srv.get("/api/job?since=0")
    assert st["running"] is False and st["entries"] == []


def test_arret_d_un_programme_long(srv):
    """Un programme qui attend une minute est tué par « Arrêter » ; une seule tâche à la fois."""
    slow = vi([
        {"id": "n1", "type": "const.string", "x": 0, "y": 0, "props": {"value": "début"}},
        {"id": "n2", "type": "console.print", "x": 100, "y": 0},
        {"id": "n3", "type": "const.i32", "x": 0, "y": 80, "props": {"value": 60000}},
        {"id": "n4", "type": "time.wait", "x": 200, "y": 80},
    ], [{"id": "w1", "from": ["n1", "out"], "to": ["n2", "x"]}, {"id": "w2", "from": ["n3", "out"], "to": ["n4", "ms"]}])
    srv.post("/api/project/create", {"name": "Lent"})
    srv.post("/api/vi/save", {"project": "Lent", "vi": "Main", "data": slow})
    code, res = srv.post("/api/build", {"project": "Lent", "run": True})
    assert res["ok"], res

    import time
    deadline = time.time() + 60
    seen = []
    since = 0
    while time.time() < deadline:
        _, st = srv.get(f"/api/job?since={since}")
        seen += st["entries"]
        since = st["next"]
        if any(e["k"] == "out" and "début" in e["t"] for e in seen):
            break
        time.sleep(0.05)
    assert st["running"] and st["phase"] == "run"                # la sortie arrive pendant l'exécution, sans attendre la fin

    assert srv.post("/api/build", {"project": "Demo", "run": False})[0] == 409
    t0 = time.time()
    assert srv.post("/api/job/stop", {})[0] == 200
    st, entries = srv.wait_job(timeout=10)
    assert time.time() - t0 < 5
    assert st["ok"] is False
    assert any(e["k"] == "err" and "Programme arrêté" in e["t"] for e in seen + entries)


# --- garde-fous -------------------------------------------------------------------------------------

def test_jeton_obligatoire(srv):
    assert srv.request("GET", "/api/state", token=False)[0] == 403
    assert srv.request("GET", "/api/state", token=False, headers={"X-Filaire-Token": "0" * 32})[0] == 403
    assert srv.request("POST", "/api/project/create", {"name": "Intrus"}, token=False)[0] == 403
    assert not os.path.exists(os.path.join(srv.workspace, "Intrus"))


def test_hote_inattendu_refuse(srv):
    """Protection contre le « DNS rebinding » : seul 127.0.0.1 ou localhost est accepté dans Host."""
    for path in ("/", "/api/state"):
        code, _ = srv.request("GET", path, headers={"Host": f"attaquant.example:{srv.port}"})
        assert code == 403
    code, _ = srv.request("GET", "/api/state", headers={"Host": f"localhost:{srv.port}"})
    assert code == 200


@pytest.mark.parametrize("name", ["../evade", "..", "a/b", "a\\b", "", " x", "x.", "CON", "nul.txt", "a:b", "*", "\u0001"])
def test_noms_dangereux_refuses(srv, name):
    before = set(os.listdir(os.path.dirname(srv.workspace)))
    assert srv.post("/api/project/create", {"name": name})[0] == 400
    assert srv.post("/api/vi/create", {"project": "Demo", "vi": name})[0] == 400
    assert srv.post("/api/vi/save", {"project": "Demo", "vi": name, "data": vi([], [])})[0] == 400
    assert srv.post("/api/vi/rename", {"project": "Demo", "vi": "Main", "newName": name})[0] == 400
    assert srv.post("/api/vi/duplicate", {"project": "Demo", "vi": "Main", "newName": name})[0] == 400
    assert srv.post("/api/project/rename", {"project": "Demo", "newName": name})[0] == 400
    assert srv.post("/api/project/duplicate", {"project": "Demo", "newName": name})[0] == 400
    assert srv.post("/api/project/example", {"example": "Demo", "name": name})[0] == 400
    assert srv.post("/api/project/delete", {"project": name})[0] == 400
    assert srv.post("/api/project/active", {"project": name})[0] == 400
    assert srv.get("/api/vi?project=" + urllib.request.quote(name) + "&vi=Main")[0] in (400, 404)
    assert set(os.listdir(os.path.dirname(srv.workspace))) == before
    assert sorted(os.listdir(os.path.join(srv.workspace, "Demo"))) == ["Main.vi.json", "Moyenne.vi.json", "project.json"]


def test_fichiers_statiques(srv):
    with urllib.request.urlopen(srv.url + "/js/main.js") as r:
        assert r.headers["Content-Type"].startswith("text/javascript")
        assert r.headers["X-Content-Type-Options"] == "nosniff"
    for path in ("/absent.js", "/../src/main.cpp", "/%2e%2e/resources/core.blocks.json", "/js/"):
        code, _ = srv.request("GET", path, token=False)
        assert code == 404, path
    assert srv.request("POST", "/", {}, token=False)[0] == 405
    assert srv.get("/api/inconnu")[0] == 404
    assert srv.request("PUT", "/api/state", {})[0] == 405


def test_la_fin_d_un_long_fichier(srv):
    """L'éditeur lit un long fichier en entier avant que l'outil ferme la liaison."""
    verifie_la_fermeture(srv.port, "/style.css", "/js/held.js")


def test_requete_mal_formee(srv):
    import socket
    with socket.create_connection(("127.0.0.1", srv.port)) as s:
        s.sendall(b"n'importe quoi\r\n\r\n")
        assert s.recv(200).startswith(b"HTTP/1.1 400")
    with socket.create_connection(("127.0.0.1", srv.port)) as s:
        s.sendall(f"POST /api/check HTTP/1.1\r\nHost: 127.0.0.1:{srv.port}\r\nX-Filaire-Token: {srv.token}\r\nContent-Length: 999999999999\r\n\r\n".encode())
        assert s.recv(200).startswith(b"HTTP/1.1 413")
    code, res = srv.request("POST", "/api/check", None, headers={"Content-Type": "application/json"})
    assert code in (400, 404)
    # Le serveur répond toujours après ces requêtes.
    assert srv.get("/api/state")[0] == 200


# --- structures ---------------------------------------------------------------------------------------

def loop_vi(stop_value=True, body=()):
    """Boucle While dont la condition d'arrêt est une constante ; body : nœuds supplémentaires du cadre."""
    loop = {
        "id": "n1", "type": "while", "x": 100, "y": 40, "w": 260, "h": 160, "tunnels": [],
        "frames": [{
            "nodes": [{"id": "n2", "type": "const.bool", "x": 120, "y": 100, "props": {"value": stop_value}}, *body],
            "wires": [{"id": "w1", "from": ["n2", "out"], "to": ["n1", "stop"]}],
        }],
    }
    return {"format": 2, "description": "", "diagram": {"nodes": [loop], "wires": []}}


def test_structures_enregistrees_et_analysees(srv):
    """Un VI à structures traverse l'API : écrit en format 2, un nœud par ligne, cadres imbriqués."""
    srv.post("/api/project/create", {"name": "Struct"})
    data = {"format": 2, "description": "", "diagram": {"nodes": [
        {"id": "n1", "type": "const.i32", "x": 0, "y": 60, "props": {"value": 3}},
        {"id": "n2", "type": "for", "x": 100, "y": 20, "w": 260, "h": 160, "props": {"shown": 0},
         "tunnels": [{"id": "t1", "kind": "shift", "y": 60}, {"id": "t2", "kind": "out", "y": 100}],
         "frames": [{"nodes": [
             {"id": "n3", "type": "const.f64", "x": 40, "y": 90, "props": {"value": 0.5}},
             {"id": "n4", "type": "num.add", "x": 140, "y": 40},
             {"id": "n5", "type": "subvi", "x": 40, "y": 120, "props": {"vi": "Aide"}},
         ], "wires": [
             {"id": "w3", "from": ["n2", "t1"], "to": ["n4", "x"]}, {"id": "w4", "from": ["n3", "out"], "to": ["n4", "y"]},
             {"id": "w5", "from": ["n4", "out"], "to": ["n2", "t1"]}, {"id": "w6", "from": ["n2", "i"], "to": ["n2", "t2"]},
         ]}]},
        {"id": "n6", "type": "const.i32", "x": 0, "y": 100, "props": {"value": 1}},
        {"id": "n7", "type": "console.print", "x": 420, "y": 80},
    ], "wires": [
        {"id": "w1", "from": ["n1", "out"], "to": ["n2", "n"]}, {"id": "w2", "from": ["n6", "out"], "to": ["n2", "t1"]},
        {"id": "w7", "from": ["n2", "t1"], "to": ["n7", "x"]},
    ]}}
    assert srv.post("/api/vi/create", {"project": "Struct", "vi": "Aide"})[0] == 200
    assert srv.post("/api/vi/save", {"project": "Struct", "vi": "Main", "data": data})[0] == 200

    text = open(os.path.join(srv.workspace, "Struct", "Main.vi.json"), encoding="utf-8").read()
    assert text.startswith('{\n  "format": 2,\n')
    assert '      {"id": "n2", "type": "for", "x": 100, "y": 20, "w": 260, "h": 160, "props": {"shown": 0}, ' \
           '"tunnels": [{"id": "t1", "kind": "shift", "y": 60}, {"id": "t2", "kind": "out", "y": 100}], "frames": [\n' in text
    assert '            {"id": "n4", "type": "num.add", "x": 140, "y": 40},\n' in text
    assert '            {"id": "w6", "from": ["n2", "i"], "to": ["n2", "t2"]}\n          ]\n        }\n      ]},\n' in text
    _, back = srv.get("/api/vi?project=Struct&vi=Main")
    assert back == data                                            # rien ne se perd à la relecture

    # Un VI sans structure reste en format 1, lisible par les versions antérieures.
    assert open(os.path.join(srv.workspace, "Struct", "Aide.vi.json"), encoding="utf-8").read().startswith('{\n  "format": 1,\n')

    # Types : le registre, entier à l'entrée, devient flottant ; les conversions sont signalées face par face.
    _, res = srv.post("/api/check", {"project": "Struct", "overrides": {}})
    main = res["vis"]["Main"]
    assert res["diagnostics"] == [] and main["ok"]
    # « nœud.broche » : face extérieure d'une structure ; « nœud:broche » : ce que voient ses cadres.
    assert main["pins"]["n2.t1"] == "f64" and main["pins"]["n2.t2"] == "i32" and main["pins"]["n2:i"] == "i32"
    assert main["pins"]["n2:t1"] == "f64" and main["pins"]["n2:t2"] == "i32" and "n2.i" not in main["pins"]
    assert main["pins"]["n4.out"] == "f64" and main["pins"]["n7.x"] == "f64"
    assert "n2.t1" in main["coerced"] and "n2.t1@0" not in main["coerced"]
    assert main["order"] == ["n1", "n6", "n2", "n7"]
    # Rang d'exécution de chaque nœud dans son cadre, et sous-VI appelés.
    assert main["sequence"] == {"n1": 1, "n6": 2, "n2": 3, "n7": 4, "n3": 1, "n5": 2, "n4": 3} and main["callees"] == ["Aide"]

    # Renommer un VI met à jour l'appel placé dans le cadre d'une structure.
    assert srv.post("/api/vi/rename", {"project": "Struct", "vi": "Aide", "newName": "Outil"})[0] == 200
    _, back = srv.get("/api/vi?project=Struct&vi=Main")
    assert back["diagram"]["nodes"][1]["frames"][0]["nodes"][2]["props"]["vi"] == "Outil"


def test_tableaux_enregistres_et_analyses(srv):
    """Tunnels indexés : un type par face de tunnel. Les commandes et indicateurs d'un VI d'avant la
    version 0.4 arrivent par l'API comme ils arrivent d'un fichier : convertis en variables."""
    srv.post("/api/project/create", {"name": "Tab"})
    loop = {"id": "n2", "type": "for", "x": 100, "y": 20, "w": 260, "h": 160,
            "tunnels": [{"id": "t1", "kind": "in", "y": 50, "mode": "index"}, {"id": "t2", "kind": "out", "y": 50, "mode": "index"},
                        {"id": "t3", "kind": "out", "y": 100}],
            "frames": [{"nodes": [{"id": "n3", "type": "num.to_i32", "x": 80, "y": 30}], "wires": [
                {"id": "w3", "from": ["n2", "t1"], "to": ["n3", "x"]}, {"id": "w4", "from": ["n3", "out"], "to": ["n2", "t2"]},
                {"id": "w5", "from": ["n2", "t1"], "to": ["n2", "t3"]},
            ]}]}
    wires = [
        {"id": "w1", "from": ["n1", "out"], "to": ["n2", "t1"]}, {"id": "w2", "from": ["n2", "t2"], "to": ["n4", "in"]},
        {"id": "w6", "from": ["n2", "t3"], "to": ["n5", "in"]},
    ]
    old = {"format": 3, "description": "", "diagram": {"nodes": [
        {"id": "n1", "type": "control", "x": 0, "y": 60, "props": {"label": "mesures", "dataType": "f64[]", "default": [1, 2.5]}},
        loop,
        {"id": "n4", "type": "indicator", "x": 420, "y": 60, "props": {"label": "arrondies", "dataType": "f64[]"}},
        {"id": "n5", "type": "indicator", "x": 420, "y": 120, "props": {"label": "dernière", "dataType": "auto"}},
    ], "wires": wires}}
    assert srv.post("/api/vi/save", {"project": "Tab", "vi": "Main", "data": old})[0] == 200
    text = open(os.path.join(srv.workspace, "Tab", "Main.vi.json"), encoding="utf-8").read()
    assert text.startswith(
        '{\n  "format": 4,\n  "description": "",\n  "variables": [\n'
        '    {"id": "n1", "name": "mesures", "type": "f64[]", "scope": "in", "default": [1, 2.5]},\n'
        '    {"id": "n4", "name": "arrondies", "type": "f64[]", "scope": "out"},\n'
        '    {"id": "n5", "name": "dernière", "type": "auto", "scope": "out"}\n'
        '  ],\n  "diagram": {\n')
    assert '"tunnels": [{"id": "t1", "kind": "in", "y": 50, "mode": "index"}, {"id": "t2", "kind": "out", "y": 50, "mode": "index"}, ' \
           '{"id": "t3", "kind": "out", "y": 100}], "frames": [\n' in text
    assert '      {"id": "n1", "type": "var", "x": 0, "y": 60, "props": {"var": "n1", "access": "read"}},\n' in text
    # Relu, c'est le modèle courant : une variable par ancien terminal, du même identifiant que son nœud.
    new = {"format": 4, "description": "", "variables": [
        {"id": "n1", "name": "mesures", "type": "f64[]", "scope": "in", "default": [1, 2.5]},
        {"id": "n4", "name": "arrondies", "type": "f64[]", "scope": "out"},
        {"id": "n5", "name": "dernière", "type": "auto", "scope": "out"},
    ], "diagram": {"nodes": [
        {"id": "n1", "type": "var", "x": 0, "y": 60, "props": {"var": "n1", "access": "read"}},
        loop,
        {"id": "n4", "type": "var", "x": 420, "y": 60, "props": {"var": "n4", "access": "write"}},
        {"id": "n5", "type": "var", "x": 420, "y": 120, "props": {"var": "n5", "access": "write"}},
    ], "wires": wires}}
    _, back = srv.get("/api/vi?project=Tab&vi=Main")
    assert back == new
    assert srv.post("/api/vi/save", {"project": "Tab", "vi": "Main", "data": new})[0] == 200
    assert open(os.path.join(srv.workspace, "Tab", "Main.vi.json"), encoding="utf-8").read() == text      # stable

    _, res = srv.post("/api/check", {"project": "Tab", "overrides": {}})
    main = res["vis"]["Main"]
    assert res["diagnostics"] == [] and main["ok"]
    pins = main["pins"]
    assert pins["n1.out"] == "f64[]" and pins["n2.t1"] == "f64[]" and pins["n2:t1"] == "f64"       # tableau dehors, élément dedans
    assert pins["n2:t2"] == "i32" and pins["n2.t2"] == "i32[]" and pins["n2.t3"] == "f64"
    assert pins["n4.in"] == "f64[]" and "n4.in" in main["coerced"]                                # i32[] converti en f64[]
    assert [(t["name"], t["type"]) for t in main["interface"]["inputs"]] == [("mesures", "f64[]")]
    assert [(t["name"], t["type"]) for t in main["interface"]["outputs"]] == [("arrondies", "f64[]"), ("dernière", "f64")]
    # Variables : type résolu (celui de « dernière » vient de ce qu'on y écrit), nombre d'accès.
    assert main["vars"]["n5"] == {"name": "dernière", "scope": "out", "type": "f64", "ident": "derniere", "reads": 0, "writes": 1}
    assert main["vars"]["n1"]["reads"] == 1 and res["globals"] == {}

    # Sans variable, un VI à tunnels indexés reste en format 3, et sans tunnel indexé en format 2 :
    # les versions antérieures de l'outil les lisent encore.
    plain = {"format": 4, "description": "", "diagram": {"nodes": [
        {"id": "n1", "type": "const.f64_array", "x": 0, "y": 60, "props": {"value": [1, 2.5]}}, loop,
        {"id": "n4", "type": "console.print", "x": 420, "y": 60}, {"id": "n5", "type": "console.print", "x": 420, "y": 120},
    ], "wires": [
        {"id": "w1", "from": ["n1", "out"], "to": ["n2", "t1"]}, {"id": "w2", "from": ["n2", "t2"], "to": ["n4", "x"]},
        {"id": "w6", "from": ["n2", "t3"], "to": ["n5", "x"]},
    ]}}
    assert srv.post("/api/vi/save", {"project": "Tab", "vi": "Main", "data": plain})[0] == 200
    assert open(os.path.join(srv.workspace, "Tab", "Main.vi.json"), encoding="utf-8").read().startswith('{\n  "format": 3,\n')
    for t in loop["tunnels"]:
        t.pop("mode", None)
    assert srv.post("/api/vi/save", {"project": "Tab", "vi": "Main", "data": plain})[0] == 200
    assert open(os.path.join(srv.workspace, "Tab", "Main.vi.json"), encoding="utf-8").read().startswith('{\n  "format": 2,\n')

    # Un fichier d'un format plus récent est refusé plutôt que mal compris.
    code, res = srv.post("/api/vi/save", {"project": "Tab", "vi": "Main", "data": dict(plain, format=99)})
    assert code == 400 and "plus récent" in res["error"]

    _, blocks = srv.get("/api/blocks?project=Tab")
    assert "Tableau" in blocks["categories"]
    by_id = {b["id"]: b for b in blocks["blocks"]}
    assert by_id["arr.index"]["inputs"][0]["type"] == "any[]" and by_id["const.f64_array"]["params"][0]["type"] == "f64[]"


def test_ancien_vi_converti_a_la_lecture(srv):
    """Un fichier d'avant la version 0.4 est servi converti, et signalé comme tel ; le disque ne change qu'à l'enregistrement."""
    srv.post("/api/project/create", {"name": "Ancien"})
    path = os.path.join(srv.workspace, "Ancien", "Main.vi.json")
    old = {"format": 1, "description": "d'avant", "diagram": {"nodes": [
        {"id": "n1", "type": "control", "x": 0, "y": 0, "props": {"label": "x", "dataType": "i32", "default": 4}},
        {"id": "n2", "type": "indicator", "x": 200, "y": 0, "props": {"label": "x", "dataType": "auto"}},
    ], "wires": [{"id": "w1", "from": ["n1", "out"], "to": ["n2", "in"]}]}}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(old, f)
    before = open(path, encoding="utf-8").read()

    code, vi = srv.get("/api/vi?project=Ancien&vi=Main")
    assert code == 200 and vi["converted"] is True and vi["format"] == 4 and vi["description"] == "d'avant"
    # Un nom, une variable : l'indicateur homonyme de la commande a été renommé.
    assert vi["variables"] == [
        {"id": "n1", "name": "x", "type": "i32", "scope": "in", "default": 4},
        {"id": "n2", "name": "x (sortie)", "type": "auto", "scope": "out"},
    ]
    assert [n["props"] for n in vi["diagram"]["nodes"]] == [{"var": "n1", "access": "read"}, {"var": "n2", "access": "write"}]
    assert open(path, encoding="utf-8").read() == before
    _, res = srv.post("/api/check", {"project": "Ancien", "overrides": {}})
    assert res["diagnostics"] == []
    assert [t["ident"] for t in res["vis"]["Main"]["interface"]["outputs"]] == ["x_sortie"]

    # Enregistré, il est au format courant et n'a plus rien de converti.
    vi.pop("converted")
    assert srv.post("/api/vi/save", {"project": "Ancien", "vi": "Main", "data": vi})[0] == 200
    code, again = srv.get("/api/vi?project=Ancien&vi=Main")
    assert again == vi and "converted" not in again
    assert open(path, encoding="utf-8").read().startswith('{\n  "format": 4,\n  "description": "d\'avant",\n  "variables": [\n')

    # Un fichier que cette version ne sait pas lire n'est pas servi, plutôt que d'être abîmé à l'enregistrement.
    with open(path, "w", encoding="utf-8") as f:
        json.dump(dict(old, format=99), f)
    code, res = srv.get("/api/vi?project=Ancien&vi=Main")
    assert code == 404 and "VI illisible" in res["error"] and "plus récent" in res["error"]


def test_variables_globales(srv):
    """Les variables globales appartiennent au projet : déclarées dans son fichier globals.json, vues de tous ses VI."""
    srv.post("/api/project/create", {"name": "Glob"})
    manifest = os.path.join(srv.workspace, "Glob", "project.json")
    dedicated = os.path.join(srv.workspace, "Glob", "globals.json")
    state = lambda: [p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "Glob"][0]
    assert state()["globals"] == [] and not os.path.exists(dedicated)

    globals_ = [
        {"id": "g1", "name": "compteur", "type": "i32", "default": 10},
        {"id": "g2", "name": "journal", "type": "string[]"},
    ]
    assert srv.post("/api/project/globals", {"project": "Glob", "globals": globals_})[0] == 200
    assert state()["globals"] == globals_
    # Un fichier à elles, une variable par ligne ; project.json n'en dit rien.
    assert open(dedicated, encoding="utf-8").read() == (
        '{\n  "format": 1,\n  "variables": [\n'
        '    {"id": "g1", "name": "compteur", "type": "i32", "default": 10},\n'
        '    {"id": "g2", "name": "journal", "type": "string[]"}\n'
        '  ]\n}\n')
    saved = json.load(open(manifest, encoding="utf-8"))
    assert "globals" not in saved and saved["main"] == "Main"

    # Listes incohérentes : refusées sans rien écrire.
    for bad, message in (
        ([{"id": "g1", "name": "a", "type": "f64"}, {"id": "g1", "name": "b", "type": "f64"}], "identifiant en double"),
        ([{"id": "g1", "name": "a", "type": "f64"}, {"id": "g2", "name": "a", "type": "i32"}], "existe déjà"),
        ([{"id": "g1", "name": "  ", "type": "f64"}], "doit avoir un nom"),
        ([{"id": "g1", "name": "a", "type": "auto"}], "n'est pas valide"),
        ([{"name": "a", "type": "f64"}], "sans identifiant"),
        ([{"id": "g1", "name": "a", "type": "f64", "const": "oui"}], "« const » vaut vrai ou faux"),
        ("pas une liste", "Liste de variables globales attendue"),
    ):
        code, res = srv.post("/api/project/globals", {"project": "Glob", "globals": bad})
        assert code == 400 and message in res["error"], res
    assert json.load(open(dedicated, encoding="utf-8"))["variables"] == globals_

    # Deux VI : « Compter » incrémente la globale, « Main » l'appelle puis la lit.
    compter = {"format": 4, "description": "", "diagram": {"nodes": [
        {"id": "n1", "type": "var", "x": 20, "y": 40, "props": {"var": "g1", "access": "read"}},
        {"id": "n2", "type": "num.inc", "x": 140, "y": 40},
        {"id": "n3", "type": "var", "x": 260, "y": 40, "props": {"var": "g1", "access": "write"}},
    ], "wires": [{"id": "w1", "from": ["n1", "out"], "to": ["n2", "x"]}, {"id": "w2", "from": ["n2", "out"], "to": ["n3", "in"]}]}}
    main = {"format": 4, "description": "", "variables": [{"id": "v1", "name": "total", "type": "auto", "scope": "out"}], "diagram": {"nodes": [
        {"id": "n1", "type": "subvi", "x": 20, "y": 40, "props": {"vi": "Compter"}},
        {"id": "n2", "type": "var", "x": 200, "y": 40, "props": {"var": "g1", "access": "read"}},
        {"id": "n3", "type": "var", "x": 340, "y": 40, "props": {"var": "v1", "access": "write"}},
    ], "wires": [{"id": "w1", "from": ["n2", "out"], "to": ["n3", "in"]}]}}
    assert srv.post("/api/vi/create", {"project": "Glob", "vi": "Compter"})[0] == 200
    assert srv.post("/api/vi/save", {"project": "Glob", "vi": "Compter", "data": compter})[0] == 200
    assert srv.post("/api/vi/save", {"project": "Glob", "vi": "Main", "data": main})[0] == 200
    # Un VI qui n'a que des accès à des globales est tout de même au format 4.
    assert open(os.path.join(srv.workspace, "Glob", "Compter.vi.json"), encoding="utf-8").read().startswith('{\n  "format": 4,\n  "description": "",\n  "diagram"')

    _, res = srv.post("/api/check", {"project": "Glob", "overrides": {}})
    assert res["diagnostics"] == []
    assert res["globals"] == {
        "g1": {"name": "compteur", "scope": "global", "type": "i32", "ident": "flg::compteur", "reads": 2, "writes": 1},
        "g2": {"name": "journal", "scope": "global", "type": "string[]", "ident": "flg::journal", "reads": 0, "writes": 0},
    }
    assert res["vis"]["Main"]["vars"]["g1"] == {"name": "compteur", "scope": "global", "type": "i32", "ident": "flg::compteur", "reads": 1, "writes": 0}
    assert res["vis"]["Main"]["callees"] == ["Compter"] and res["vis"]["Main"]["sequence"] == {"n1": 1, "n2": 2, "n3": 3}

    _, res = srv.post("/api/codegen", {"project": "Glob", "vi": "Main", "overrides": {}})
    code = {f["name"]: f["content"] for f in res["files"]}
    assert "    total = flg::compteur;\n" in code["vi_Main.cpp"] and '#include "fl_globals.h"\n' in code["vi_Main.cpp"]

    srv.post("/api/build", {"project": "Glob", "run": True, "args": []})
    st, entries = srv.wait_job()
    assert st["ok"] and "total = 11\n" in [e["t"] for e in entries], entries

    # Une globale encore utilisée par un VI enregistré ne se retire pas ; l'autre, si.
    code, res = srv.post("/api/project/globals", {"project": "Glob", "globals": globals_[1:]})
    assert code == 400 and "« compteur » est encore utilisée par le VI « Compter »" in res["error"]
    assert srv.post("/api/project/globals", {"project": "Glob", "globals": globals_[:1]})[0] == 200
    # Renommée, elle garde son identifiant : les VI n'ont pas à changer.
    renamed = [dict(globals_[0], name="appels")]
    assert srv.post("/api/project/globals", {"project": "Glob", "globals": renamed})[0] == 200
    _, res = srv.post("/api/check", {"project": "Glob", "overrides": {}})
    assert res["diagnostics"] == [] and res["globals"]["g1"]["ident"] == "flg::appels"
    # Une variable d'un VI ne peut pas porter le nom d'une globale.
    main["variables"][0]["name"] = "appels"
    _, res = srv.post("/api/check", {"project": "Glob", "overrides": {"Main": main}})
    assert [d["message"] for d in res["diagnostics"]] == ["La variable « appels » porte le nom d'une variable globale du projet."]

    # Constante, avec sa description : « Compter » y écrit, ce qui devient une erreur de ce VI.
    constant = [dict(renamed[0], const=True, description="  nombre d'appels  ")]
    assert srv.post("/api/project/globals", {"project": "Glob", "globals": constant})[0] == 200
    assert state()["globals"] == [{"id": "g1", "name": "appels", "type": "i32", "default": 10, "const": True, "description": "nombre d'appels"}]
    _, res = srv.post("/api/check", {"project": "Glob", "overrides": {}})
    assert [(d["vi"], d["node"], d["message"]) for d in res["diagnostics"] if d["severity"] == "error"][0] == (
        "Compter", "n3", "« appels » est une constante du projet : elle se lit, elle ne s'écrit pas.")
    assert res["globals"]["g1"]["const"] is True
    # Les deux fichiers générés pour les globales, sans passer par un VI : la page qui les déclare les montre.
    _, res = srv.post("/api/codegen", {"project": "Glob", "globals": True, "overrides": {}})
    code = {f["name"]: f["content"] for f in res["files"]}
    assert sorted(code) == ["fl_globals.cpp", "fl_globals.h"]
    assert "inline constexpr int32_t appels = 10;   // « appels » : nombre d'appels\n" in code["fl_globals.h"]

    # La dernière globale retirée, son fichier disparaît.
    assert srv.post("/api/vi/delete", {"project": "Glob", "vi": "Compter"})[0] == 200
    main["variables"][0]["name"] = "total"
    main["diagram"]["nodes"] = main["diagram"]["nodes"][2:]
    main["diagram"]["wires"] = []
    assert srv.post("/api/vi/save", {"project": "Glob", "vi": "Main", "data": main})[0] == 200
    assert srv.post("/api/project/globals", {"project": "Glob", "globals": []})[0] == 200
    assert not os.path.exists(dedicated) and state()["globals"] == []


def test_globales_d_un_projet_0_4(srv):
    """Un projet de la 0.4 garde ses globales dans project.json jusqu'à leur première modification."""
    d = os.path.join(srv.workspace, "Ancien")
    os.makedirs(d)
    legacy = [{"id": "g1", "name": "seuil", "type": "f64", "default": 2.5}]
    with open(os.path.join(d, "project.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "name": "Ancien", "type": "exe", "main": "Main", "globals": legacy}, f)
    with open(os.path.join(d, "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 4, "description": "", "diagram": {"nodes": [
            {"id": "n1", "type": "var", "x": 20, "y": 40, "props": {"var": "g1", "access": "read"}},
            {"id": "n2", "type": "console.print", "x": 200, "y": 40}], "wires": [{"id": "w1", "from": ["n1", "out"], "to": ["n2", "x"]}]}}, f)
    state = lambda: [p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "Ancien"][0]
    assert state()["globals"] == legacy
    assert srv.post("/api/check", {"project": "Ancien", "overrides": {}})[1]["diagnostics"] == []
    # Lire ne réécrit rien.
    assert "globals" in json.load(open(os.path.join(d, "project.json"), encoding="utf-8")) and not os.path.exists(os.path.join(d, "globals.json"))

    changed = [dict(legacy[0], default=4)]
    assert srv.post("/api/project/globals", {"project": "Ancien", "globals": changed})[0] == 200
    assert json.load(open(os.path.join(d, "globals.json"), encoding="utf-8")) == {"format": 1, "variables": changed}
    manifest = json.load(open(os.path.join(d, "project.json"), encoding="utf-8"))
    assert manifest == {"format": 1, "name": "Ancien", "type": "exe", "main": "Main"}
    assert state()["globals"] == changed


def running(path):
    """Processus dont l'exécutable est « path »."""
    import subprocess
    return subprocess.run(["pgrep", "-f", path], capture_output=True, text=True).stdout.split()


def start_endless(srv, name):
    """Lance un programme qui boucle sans fin et attend qu'il tourne ; renvoie le chemin de l'exécutable."""
    import time
    srv.post("/api/project/create", {"name": name})
    srv.post("/api/vi/save", {"project": name, "vi": "Main", "data": loop_vi(stop_value=False)})
    code, res = srv.post("/api/build", {"project": name, "run": True})
    assert res["ok"], res
    exe = os.path.join(srv.workspace, name, "build", "bin", name)
    deadline = time.time() + 60
    while time.time() < deadline and not running(exe):
        time.sleep(0.05)
    assert running(exe)
    return exe


def test_boucle_sans_fin_arretee(srv):
    import time
    exe = start_endless(srv, "SansFin")
    assert srv.post("/api/job/stop", {})[0] == 200
    st, entries = srv.wait_job(timeout=10)
    assert st["ok"] is False and any("Programme arrêté" in e["t"] for e in entries)
    time.sleep(0.2)
    assert not running(exe)


@pytest.mark.parametrize("how", ["terminate", "kill"])
def test_le_programme_ne_survit_pas_a_l_outil(how):
    """Fermer l'outil pendant qu'un programme boucle sans fin : le programme s'arrête avec lui."""
    import time
    srv = Server().start()
    try:
        exe = start_endless(srv, "Orphelin")
        getattr(srv.proc, how)()                                    # SIGTERM (fermeture normale) ou SIGKILL
        srv.proc.wait(timeout=5)
        deadline = time.time() + 5
        while time.time() < deadline and running(exe):
            time.sleep(0.05)
        assert not running(exe)
    finally:
        import subprocess
        subprocess.run(["pkill", "-f", os.path.join(srv.workspace, "Orphelin")], capture_output=True)
        srv.stop()


# --- Projets et workspace (0.7) ---------------------------------------------------------------

def read_json(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return json.load(f)


def project_names(srv):
    return [p["name"] for p in srv.get("/api/state")[1]["projects"]]


def trash(srv):
    path = os.path.join(srv.workspace, ".corbeille")
    return sorted(os.listdir(path)) if os.path.isdir(path) else []


STAMP = r" \(\d{4}-\d{2}-\d{2} \d{2}\.\d{2}\.\d{2}\)"


def test_projet_actif(srv):
    """Le projet actif est un réglage du workspace ; à défaut, c'est le premier projet. Un projet
    qui arrive dans le workspace le devient."""
    assert srv.get("/api/state")[1]["active"] == "Demo"
    assert not os.path.exists(os.path.join(srv.workspace, "filaire.workspace.json"))     # rien n'est écrit pour autant
    assert srv.post("/api/project/active", {"project": "DemoBoucles"})[0] == 200
    assert srv.get("/api/state")[1]["active"] == "DemoBoucles"
    assert read_json(srv.workspace, "filaire.workspace.json")["activeProject"] == "DemoBoucles"
    code, res = srv.post("/api/project/active", {"project": "Absent"})
    assert code == 400 and "introuvable" in res["error"]
    # Les autres réglages du workspace ne l'effacent pas.
    assert srv.post("/api/settings", {"debug": True})[0] == 200
    assert read_json(srv.workspace, "filaire.workspace.json") == {"activeProject": "DemoBoucles", "debug": True}

    assert srv.post("/api/project/create", {"name": "Banc"})[0] == 200
    assert srv.get("/api/state")[1]["active"] == "Banc"
    # Le dossier du projet actif disparaît (retiré à la main) : le premier projet prend sa place.
    os.rename(os.path.join(srv.workspace, "Banc"), os.path.join(srv.tmp, "Banc"))
    assert srv.get("/api/state")[1]["active"] == "Demo"


def test_renommer_dupliquer_supprimer_un_projet(srv):
    import re
    ws = srv.workspace
    srv.post("/api/project/active", {"project": "DemoBoucles"})
    assert srv.post("/api/project/rename", {"project": "DemoBoucles", "newName": "Boucles"})[0] == 200
    assert os.path.isdir(os.path.join(ws, "Boucles")) and not os.path.exists(os.path.join(ws, "DemoBoucles"))
    assert read_json(ws, "Boucles", "project.json")["name"] == "Boucles"
    _, st = srv.get("/api/state")
    assert st["active"] == "Boucles" and "Boucles" in project_names(srv)             # le projet actif a suivi
    assert next(p for p in st["projects"] if p["name"] == "Boucles")["vis"] == ["Main", "Pas RC"]
    code, res = srv.post("/api/project/rename", {"project": "Boucles", "newName": "demo"})
    assert code == 400 and "existe déjà" in res["error"]                             # même nom qu'un autre, à la casse près
    assert srv.post("/api/project/rename", {"project": "Boucles", "newName": "boucles"})[0] == 200   # sa propre casse, elle, se change
    assert "boucles" in project_names(srv) and "Boucles" not in project_names(srv)
    assert srv.post("/api/project/rename", {"project": "Absent", "newName": "X"})[0] == 400

    # Dupliquer : tout le projet, sauf son dossier build.
    os.makedirs(os.path.join(ws, "DemoBlocsCpp", "build", "bin"))
    with open(os.path.join(ws, "DemoBlocsCpp", "build", "bin", "vieux"), "w") as f:
        f.write("x")
    assert srv.post("/api/project/duplicate", {"project": "DemoBlocsCpp", "newName": "Blocs copie"})[0] == 200
    assert sorted(os.listdir(os.path.join(ws, "Blocs copie"))) == ["Triangle.vi.json", "blocs", "project.json"]
    assert sorted(os.listdir(os.path.join(ws, "Blocs copie", "blocs"))) == sorted(os.listdir(os.path.join(ws, "DemoBlocsCpp", "blocs")))
    assert read_json(ws, "Blocs copie", "project.json") == dict(read_json(ws, "DemoBlocsCpp", "project.json"), name="Blocs copie")
    assert srv.get("/api/state")[1]["active"] == "Blocs copie"
    assert srv.post("/api/project/duplicate", {"project": "DemoBlocsCpp", "newName": "blocs COPIE"})[0] == 400
    assert srv.post("/api/check", {"project": "Blocs copie", "overrides": {}})[1]["diagnostics"] == []

    # Supprimer : le dossier part dans la corbeille du workspace, entier, sous un nom daté.
    assert srv.post("/api/project/delete", {"project": "Blocs copie"})[0] == 200
    assert "Blocs copie" not in project_names(srv)
    assert srv.get("/api/state")[1]["active"] == "Demo"                              # il était actif : le premier projet le remplace
    assert "activeProject" not in read_json(ws, "filaire.workspace.json")
    (gone,) = trash(srv)
    assert re.fullmatch("Blocs copie" + STAMP, gone)
    assert sorted(os.listdir(os.path.join(ws, ".corbeille", gone))) == ["Triangle.vi.json", "blocs", "project.json"]
    assert srv.post("/api/project/delete", {"project": "Blocs copie"})[0] == 400
    # La corbeille n'est pas un projet, et son nom ne peut pas en devenir un.
    assert ".corbeille" not in project_names(srv)
    assert srv.post("/api/project/create", {"name": ".corbeille"})[0] == 400

    # Deux suppressions du même nom dans la même seconde ne s'écrasent pas.
    for _ in range(2):
        assert srv.post("/api/project/create", {"name": "Jetable"})[0] == 200
        assert srv.post("/api/project/delete", {"project": "Jetable"})[0] == 200
    assert len([n for n in trash(srv) if n.startswith("Jetable")]) == 2


def test_dupliquer_et_supprimer_un_vi(srv):
    import re
    ws = srv.workspace
    assert srv.post("/api/vi/duplicate", {"project": "Demo", "vi": "Moyenne", "newName": "Moyenne 2"})[0] == 200
    with open(os.path.join(ws, "Demo", "Moyenne.vi.json"), "rb") as a, open(os.path.join(ws, "Demo", "Moyenne 2.vi.json"), "rb") as b:
        assert a.read() == b.read()
    assert srv.post("/api/vi/duplicate", {"project": "Demo", "vi": "Moyenne", "newName": "moyenne 2"})[0] == 400
    assert srv.post("/api/vi/duplicate", {"project": "Demo", "vi": "Absent", "newName": "X"})[0] == 400
    assert srv.post("/api/vi/duplicate", {"project": "Demo", "vi": "Moyenne", "newName": "a/b"})[0] == 400
    # Qui appelle qui : l'état le dit, l'éditeur en tire l'arborescence des sous-VI.
    demo = srv.get("/api/state")[1]["projects"][0]
    assert demo["vis"] == ["Main", "Moyenne", "Moyenne 2"] and demo["calls"] == {"Main": ["Moyenne"]}

    assert srv.post("/api/vi/delete", {"project": "Demo", "vi": "Moyenne 2"})[0] == 200
    assert not os.path.exists(os.path.join(ws, "Demo", "Moyenne 2.vi.json"))
    (gone,) = trash(srv)
    assert re.fullmatch("Demo - Moyenne 2" + STAMP + r"\.vi\.json", gone)
    assert read_json(ws, ".corbeille", gone) == read_json(ws, "Demo", "Moyenne.vi.json")   # entier : il se ressort à la main


def test_exemples_et_import(srv):
    import shutil
    ws = srv.workspace
    _, res = srv.get("/api/examples")
    assert [e["name"] for e in res["examples"]] == ["Demo", "DemoBibliotheque", "DemoBlocsCpp", "DemoBluetooth", "DemoBoucles", "DemoCadence", "DemoCadreWeb", "DemoCases", "DemoClasses", "DemoClusters", "DemoCode", "DemoDictionnaire", "DemoDll", "DemoEvenements", "DemoFaceAvant", "DemoFichiers", "DemoGatt", "DemoGenerique", "DemoGestes", "DemoGlobalesIHM", "DemoGraphes", "DemoHeritage", "DemoIHM", "DemoIHMTextuelle", "DemoImage", "DemoInstruments", "DemoJournal", "DemoJson", "DemoLiaisons", "DemoMethodes", "DemoOperateurs", "DemoParallele", "DemoPopups", "DemoProprietes", "DemoRappels", "DemoReglages", "DemoSequence", "DemoSon", "DemoSpecialisation", "DemoSsh", "DemoStatiques", "DemoSurcharge", "DemoSynchro", "DemoSysteme", "DemoTableauDeBord", "DemoTableaux", "DemoTaches", "DemoTextuel", "DemoTrames", "DemoVanne", "DemoVariables", "DemoVideo", "DemoVoies", "DemoVueBureau", "DemoVueDessinee", "DemoVueEcrans", "DemoVueFenetres", "DemoVueMenus", "DemoVueOnglets", "DemoVueTableur", "DemoVueWeb", "DemoWeb", "DemoWifi"]
    assert res["examples"][0]["description"].startswith("VI principal de l'exemple")
    assert all(e["description"] for e in res["examples"])

    # Un exemple s'ajoute sous le nom voulu, à côté de celui qui s'y trouve déjà.
    assert srv.post("/api/project/example", {"example": "DemoBlocsCpp", "name": "Essai"})[0] == 200
    for root, _, files in os.walk(os.path.join(ws, "DemoBlocsCpp")):
        for name in files:
            rel = os.path.relpath(os.path.join(root, name), os.path.join(ws, "DemoBlocsCpp"))
            if rel == "project.json":
                continue
            with open(os.path.join(root, name), "rb") as a, open(os.path.join(ws, "Essai", rel), "rb") as b:
                assert a.read() == b.read(), rel
    assert read_json(ws, "Essai", "project.json")["name"] == "Essai"
    assert srv.get("/api/state")[1]["active"] == "Essai"
    code, res = srv.post("/api/project/example", {"example": "Demo"})                 # sans nom : celui de l'exemple, déjà pris
    assert code == 400 and "existe déjà" in res["error"]
    for bad in ("Absent", "../web", "", "Demo/.."):
        assert srv.post("/api/project/example", {"example": bad, "name": "Autre"})[0] == 400
    assert not os.path.exists(os.path.join(ws, "Autre"))

    # Importer : la copie d'un dossier de projet rangé ailleurs, sans son dossier build.
    ext = os.path.join(srv.tmp, "ailleurs", "Triangle")
    shutil.copytree(os.path.join(ws, "DemoBlocsCpp"), ext)
    os.makedirs(os.path.join(ext, "build", "gen"))
    assert srv.post("/api/project/import", {"path": ext})[1] == {"ok": True, "name": "Triangle"}
    assert sorted(os.listdir(os.path.join(ws, "Triangle"))) == ["Triangle.vi.json", "blocs", "project.json"]
    assert read_json(ws, "Triangle", "project.json")["name"] == "Triangle"
    assert srv.get("/api/state")[1]["active"] == "Triangle"
    assert srv.post("/api/project/import", {"path": ext})[0] == 400                   # ce nom est pris
    assert srv.post("/api/project/import", {"path": '"' + ext + os.sep + '"', "name": "Triangle 2"})[0] == 200   # chemin collé, entre guillemets
    assert os.path.isfile(os.path.join(ws, "Triangle 2", "blocs", "geometry.h"))
    assert os.path.isdir(ext)                                                         # l'original reste où il est

    code, res = srv.post("/api/project/import", {"path": os.path.join(srv.tmp, "ailleurs"), "name": "Rien"})
    assert code == 400 and "project.json" in res["error"]
    assert srv.post("/api/project/import", {"path": "ailleurs/Triangle", "name": "Relatif"})[0] == 400
    assert srv.post("/api/project/import", {"path": ext, "name": "a/b"})[0] == 400
    # Un dossier qui contient le workspace ne s'y copie pas lui-même.
    with open(os.path.join(srv.tmp, "project.json"), "w", encoding="utf-8") as f:
        f.write('{"format": 1, "name": "Piège", "type": "exe", "main": "Main"}')
    code, res = srv.post("/api/project/import", {"path": srv.tmp, "name": "Piège"})
    assert code == 400 and "contient le workspace" in res["error"]
    assert not os.path.exists(os.path.join(ws, "Piège"))
    # Ni un dossier énorme, qui n'est sans doute pas un projet.
    big = os.path.join(srv.tmp, "gros")
    os.makedirs(big)
    shutil.copy(os.path.join(ext, "project.json"), big)
    for k in range(2001):
        open(os.path.join(big, f"f{k}.txt"), "w").close()
    code, res = srv.post("/api/project/import", {"path": big})
    assert code == 400 and "plus de 2000 fichiers" in res["error"]
    assert not os.path.exists(os.path.join(ws, "gros"))


def lister(srv, path=None, **options):
    """Le contenu d'un dossier, tel que le navigateur de fichiers le demande : (code, réponse)."""
    query = dict(options, **({} if path is None else {"path": path}))
    return srv.get("/api/fs/list" + ("?" + urllib.parse.urlencode(query) if query else ""))


def noms(entries):
    return [e["name"] for e in entries]


def test_parcourir_les_dossiers(srv):
    """Les dossiers, tels que le navigateur de fichiers les demande : sans chemin, le dossier qui contient le workspace ;
    qui est un projet ou un workspace, sur demande seulement (« marks ») ; rien au-dessus de la racine ; des noms triés ;
    un chemin qui ne mène nulle part, dit sans code d'erreur HTTP."""
    import shutil
    ws = srv.workspace
    _, ls = lister(srv)                                                               # sans chemin : le dossier qui contient le workspace
    assert ls["path"] == srv.tmp and ls["parent"] == os.path.dirname(srv.tmp)
    assert noms(ls["dirs"]) == ["ws"] and ls["files"] == []
    assert ls["dirs"][0]["project"] is False and ls["dirs"][0]["workspace"] is False  # qui est quoi ne se dit que sur demande
    assert lister(srv, marks=1)[1]["dirs"][0]["workspace"] is True                    # il contient des projets
    assert ls["roots"] == ["/"] and ls["home"] == os.environ.get("HOME", "") and not ls["isProject"] and not ls["isWorkspace"]
    # Un workspace vide se reconnaît à ses réglages, dès qu'il en a.
    os.makedirs(os.path.join(srv.tmp, "vide"))
    vide = lister(srv, marks=1)[1]["dirs"][0]
    assert (vide["name"], vide["project"], vide["workspace"]) == ("vide", False, False)
    with open(os.path.join(srv.tmp, "vide", "filaire.workspace.json"), "w") as f:
        f.write("{}")
    assert lister(srv, marks=1)[1]["dirs"][0]["workspace"] is True
    shutil.rmtree(os.path.join(srv.tmp, "vide"))

    srv.post("/api/project/create", {"name": "Jetable"})
    srv.post("/api/project/delete", {"project": "Jetable"})
    _, ls = lister(srv, ws, marks=1)
    assert ls["isWorkspace"] and ls["projects"] == 63 and not ls["truncated"]
    assert noms(ls["dirs"]) == ["Demo", "DemoBibliotheque", "DemoBlocsCpp", "DemoBluetooth", "DemoBoucles", "DemoCadence", "DemoCadreWeb", "DemoCases", "DemoClasses", "DemoClusters", "DemoCode", "DemoDictionnaire", "DemoDll", "DemoEvenements", "DemoFaceAvant", "DemoFichiers", "DemoGatt", "DemoGenerique", "DemoGestes", "DemoGlobalesIHM", "DemoGraphes", "DemoHeritage", "DemoIHM", "DemoIHMTextuelle", "DemoImage", "DemoInstruments", "DemoJournal", "DemoJson", "DemoLiaisons", "DemoMethodes", "DemoOperateurs", "DemoParallele", "DemoPopups", "DemoProprietes", "DemoRappels", "DemoReglages", "DemoSequence", "DemoSon", "DemoSpecialisation", "DemoSsh", "DemoStatiques", "DemoSurcharge", "DemoSynchro", "DemoSysteme", "DemoTableauDeBord", "DemoTableaux", "DemoTaches", "DemoTextuel", "DemoTrames", "DemoVanne", "DemoVariables", "DemoVideo", "DemoVoies", "DemoVueBureau", "DemoVueDessinee", "DemoVueEcrans", "DemoVueFenetres", "DemoVueMenus", "DemoVueOnglets", "DemoVueTableur", "DemoVueWeb", "DemoWeb", "DemoWifi"]
    assert all(d["project"] for d in ls["dirs"])                                      # la corbeille, dossier caché, n'y figure pas
    assert lister(srv, ws)[1]["projects"] == 0                                        # sans « marks », personne n'a regardé dans les dossiers
    _, ls = lister(srv, os.path.join(ws, "Demo") + os.sep)
    assert ls["isProject"] and ls["path"] == os.path.join(ws, "Demo") and ls["dirs"] == []
    assert lister(srv, "/")[1]["parent"] == ""
    # Les noms sont triés sans tenir compte de la casse.
    for name in ("b", "A", "c"):
        os.makedirs(os.path.join(srv.tmp, "tri", name))
    assert noms(lister(srv, os.path.join(srv.tmp, "tri"))[1]["dirs"]) == ["A", "b", "c"]
    # Un chemin saisi à la main peut ne mener nulle part : la réponse le dit, sans code d'erreur HTTP.
    for bad, why in ((os.path.join(ws, "Absent"), "Dossier introuvable"), (os.path.join(ws, "Demo", "project.json", "x"), "Dossier introuvable"),
                     ("relatif", "chemin complet")):
        code, res = lister(srv, bad)
        assert code == 200 and res["ok"] is False and why in res["error"], bad


def test_parcourir_les_fichiers(srv):
    """Le navigateur de fichiers montre aussi les fichiers : leur taille, leur date, ce qui est caché sur demande."""
    import time
    ws = srv.workspace
    _, ls = lister(srv, os.path.join(ws, "Demo"))
    assert noms(ls["files"]) == ["Main.vi.json", "Moyenne.vi.json", "project.json"] and ls["dirs"] == []
    for f in ls["files"]:
        assert f["size"] == os.path.getsize(os.path.join(ws, "Demo", f["name"]))
        assert abs(f["mtime"] - os.path.getmtime(os.path.join(ws, "Demo", f["name"]))) < 2      # des secondes depuis 1970
        assert "hidden" not in f and "project" not in f
    # La date d'un fichier est la sienne, pas celle du jour ; celle d'un dossier aussi.
    banc = os.path.join(srv.tmp, "banc")
    os.makedirs(os.path.join(banc, "Mesures été"))
    for name, size in (("notes.txt", 420), ("Relevé 2.csv", 0), ("relevé 10.csv", 3), (".caché", 7)):
        with open(os.path.join(banc, name), "wb") as f:
            f.write(b"x" * size)
    old = time.time() - 400 * 86400
    os.utime(os.path.join(banc, "notes.txt"), (old, old))
    os.utime(os.path.join(banc, "Mesures été"), (old - 3600, old - 3600))
    os.makedirs(os.path.join(banc, ".git"))
    _, ls = lister(srv, banc)
    assert noms(ls["dirs"]) == ["Mesures été"] and noms(ls["files"]) == ["notes.txt", "relevé 10.csv", "Relevé 2.csv"]   # c'est l'éditeur qui trie 2 avant 10
    assert [f["size"] for f in ls["files"]] == [420, 3, 0]
    assert abs(ls["files"][0]["mtime"] - old) < 2 and abs(ls["dirs"][0]["mtime"] - (old - 3600)) < 2
    # Ce que le système cache (un nom qui commence par un point) ne se montre que si on le demande, et se dit caché.
    _, ls = lister(srv, banc, hidden=1)
    assert noms(ls["dirs"]) == [".git", "Mesures été"] and noms(ls["files"]) == [".caché", "notes.txt", "relevé 10.csv", "Relevé 2.csv"]
    assert ls["dirs"][0]["hidden"] is True and ls["files"][0]["hidden"] is True and "hidden" not in ls["files"][1]
    # Le chemin d'un fichier donne son dossier, et le nomme : c'est ainsi que l'on retrouve la valeur d'une constante.
    _, ls = lister(srv, os.path.join(banc, "notes.txt"))
    assert ls["ok"] and ls["path"] == banc and ls["file"] == "notes.txt" and "notes.txt" in noms(ls["files"])
    _, ls = lister(srv, os.path.join(banc, ".caché"))                                 # caché ou non, ce fichier-là se montre
    assert ls["file"] == ".caché" and noms(ls["files"]) == [".caché", "notes.txt", "relevé 10.csv", "Relevé 2.csv"] and noms(ls["dirs"]) == ["Mesures été"]
    assert "file" not in lister(srv, banc)[1]
    # Ni un tube ni un lien cassé ne sont des fichiers à choisir ; un lien vers un fichier en est un.
    os.mkfifo(os.path.join(banc, "tube"))
    os.symlink(os.path.join(banc, "absent"), os.path.join(banc, "lien cassé"))
    os.symlink(os.path.join(banc, "notes.txt"), os.path.join(banc, "lien.txt"))
    assert noms(lister(srv, banc)[1]["files"]) == ["lien.txt", "notes.txt", "relevé 10.csv", "Relevé 2.csv"]
    # Un dossier énorme est tronqué, et le dit.
    gros = os.path.join(srv.tmp, "gros")
    os.makedirs(gros)
    for k in range(5003):
        open(os.path.join(gros, f"f{k:04d}.txt"), "w").close()
    _, ls = lister(srv, gros)
    assert ls["truncated"] is True and len(ls["files"]) == 5000
    assert lister(srv, banc)[1]["truncated"] is False


def test_les_emplacements_du_navigateur_de_fichiers(monkeypatch, tmp_path):
    """Le workspace, le dossier personnel, le Bureau, les Documents et les Téléchargements là où le système les range,
    puis les disques. Le dossier personnel est celui de l'essai : celui de qui lance les essais ne dit rien de sûr."""
    home = tmp_path / "moi"
    for name in ("Bureau", "Mes documents", "Downloads", ".config"):
        (home / name).mkdir(parents=True)
    # Un bureau en français range ses dossiers sous des noms que user-dirs.dirs donne ; ce qu'il ne dit pas se cherche
    # sous les noms d'usage.
    (home / ".config" / "user-dirs.dirs").write_text(
        '# commentaire\nXDG_DESKTOP_DIR="$HOME/Bureau"\nXDG_DOCUMENTS_DIR="$HOME/Mes documents"\nXDG_MUSIC_DIR="$HOME/Musique"\n', encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    with Server() as srv:
        code, res = srv.get("/api/fs/places")
        assert code == 200 and res["ok"] is True and res["sep"] == os.sep
        assert res["places"] == [
            {"id": "workspace", "path": srv.workspace},
            {"id": "home", "path": str(home)},
            {"id": "desktop", "path": str(home / "Bureau")},
            {"id": "documents", "path": str(home / "Mes documents")},
            {"id": "downloads", "path": str(home / "Downloads")},
            {"id": "root", "path": "/"},
        ]
        # Un dossier que user-dirs.dirs annonce et qui n'existe pas n'est pas proposé : on retombe sur le nom d'usage,
        # ou sur rien. Sans bureau (XDG le dit en donnant le dossier personnel), pas de Bureau.
        (home / ".config" / "user-dirs.dirs").write_text('XDG_DESKTOP_DIR="$HOME/"\nXDG_DOCUMENTS_DIR="$HOME/Absent"\nXDG_DOWNLOAD_DIR="/nulle/part"\n', encoding="utf-8")
        (home / "Bureau").rmdir()
        (home / "Documents").mkdir()
        assert [(p["id"], p["path"]) for p in srv.get("/api/fs/places")[1]["places"]][2:] == [
            ("documents", str(home / "Documents")), ("downloads", str(home / "Downloads")), ("root", "/")]
    # Sans dossier personnel connu, il reste le workspace et les disques.
    monkeypatch.setenv("HOME", str(tmp_path / "personne"))
    with Server() as srv:
        assert [p["id"] for p in srv.get("/api/fs/places")[1]["places"]] == ["workspace", "root"]


def test_les_emplacements_sous_windows(tmp_path):
    """La branche Windows de ces emplacements, exécutée contre un faux Windows (tests/banc_dossiers_windows.cpp) : le Bureau
    et les Documents là où « User Shell Folders » les range — dans OneDrive quand il les sauvegarde —, lus tels quels puis
    développés ; les noms d'usage quand le registre ne dit rien ou se trompe ; les lecteurs ; ce que l'explorateur
    cache, par son nom ou par ses attributs ; et un programme cherché dans le PATH, alias du Microsoft Store compris. Un vrai
    Windows ne l'a jamais exécutée."""
    banc = str(tmp_path / "banc")
    racine = tmp_path / "racine"
    racine.mkdir()
    src = os.path.join(ROOT, "src")
    r = subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-DFL_FAKE_WINDOWS", "-I", os.path.join(ROOT, "tests", "winstub"), "-I", src,
                        os.path.join(ROOT, "tests", "banc_dossiers_windows.cpp"), os.path.join(src, "util.cpp"), "-Wl,--unresolved-symbols=ignore-all", "-o", banc],
                       capture_output=True, text=True, timeout=180)
    assert r.returncode == 0 and r.stderr == "", r.stderr
    lignes = subprocess.run([banc, str(racine)], capture_output=True, text=True, check=True, timeout=60).stdout.splitlines()
    moi = "<racine>/Users/jerry/"
    cle = "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\User Shell Folders"
    assert lignes == [
        f"onedrive|desktop={moi}OneDrive/Bureau", f"onedrive|documents={moi}OneDrive/Documents", f"onedrive|downloads={moi}Downloads",
        # Trois lectures du registre, chacune telle quelle : la demander développée est refusé pour une valeur à développer.
        f"registre|{cle}|Desktop|REG_SZ REG_EXPAND_SZ sans développer",
        f"registre|{cle}|Personal|REG_SZ REG_EXPAND_SZ sans développer",
        f"registre|{cle}|{{374DE290-123F-4565-9164-39C4925E467B}}|REG_SZ REG_EXPAND_SZ sans développer",
        f"en clair|documents={moi}Mes mesures été",
        f"registre muet|desktop={moi}Bureau", f"registre muet|documents={moi}Documents",
        f"valeurs sans suite|desktop={moi}Desktop", f"valeurs sans suite|documents={moi}Documents", f"valeurs sans suite|downloads={moi}Downloads",
        f"le dossier personnel|documents={moi}Documents",
        f"valeur trop longue|desktop={moi}Desktop",
        "sans dossier personnel|aucun",
        "lecteurs|C:\\ D:\\ Z:\\",
        "caché|C:/Users/jerry/AppData|oui", "caché|C:/Users/jerry/ntuser.dat|oui", "caché|C:/Users/jerry/Bureau/desktop.ini|oui",
        "caché|C:/Users/jerry/Documents|non", "caché|C:/Users/jerry/Mesures été/relevé.csv|non",
        "caché|C:/Users/jerry/.gitconfig|oui", "caché|C:/$Recycle.Bin|oui", "caché|C:/Users/jerry/inconnu.txt|non",
        # Un programme du Microsoft Store : son alias, à défaut d'un vrai programme de ce nom.
        "dans le PATH|python|<racine>/mes outils/python.exe", "dans le PATH|python3|<racine>/WindowsApps/python3.exe",
        "dans le PATH|7z|<racine>/mes outils/7z.exe", "dans le PATH|dossier|", "dans le PATH|jonction|", "dans le PATH|illisible|", "dans le PATH|absent|",
    ]


def test_nouveau_dossier_depuis_le_navigateur_de_fichiers(srv):
    """« Nouveau dossier » : un dossier de ce nom, créé là où le navigateur de fichiers est. Un nom déjà pris, un nom que
    Windows refuserait, un dossier absent : la réponse le dit, et rien n'est créé."""
    banc = os.path.join(srv.tmp, "banc")
    os.makedirs(banc)
    code, res = srv.post("/api/fs/mkdir", {"path": banc, "name": "  Mesures été  "})  # les espaces autour ne comptent pas
    assert code == 200 and res == {"ok": True, "path": os.path.join(banc, "Mesures été"), "name": "Mesures été"}
    assert os.path.isdir(os.path.join(banc, "Mesures été"))
    # Un nom pris, un nom refusé, un dossier absent : la réponse le dit, sans code d'erreur HTTP — ce ne sont pas des anomalies.
    code, res = srv.post("/api/fs/mkdir", {"path": banc, "name": "Mesures été"})
    assert code == 200 and res["ok"] is False and "« Mesures été » existe déjà dans ce dossier" in res["error"]
    open(os.path.join(banc, "notes"), "w").close()
    assert "existe déjà" in srv.post("/api/fs/mkdir", {"path": banc, "name": "notes"})[1]["error"]   # un fichier de ce nom aussi
    # Un dossier n'est pas un projet : un nom sans lettre latine, un nom caché sont permis ; ce que Windows refuse ne l'est pas.
    for name in ("日本語", ".cache", "2026"):
        assert srv.post("/api/fs/mkdir", {"path": banc, "name": name})[0] == 200, name
        assert os.path.isdir(os.path.join(banc, name))
    for name, why in (("a/b", "caractères interdits"), ("..", "finir par un point"), ("", "le nom est vide"), ("con", "réservé par Windows"),
                      ("a\\b", "caractères interdits"), ("fin.", "finir par un point"), ("x" * 201, "trop long")):
        code, res = srv.post("/api/fs/mkdir", {"path": banc, "name": name})
        assert code == 200 and res["ok"] is False and "Nom de dossier refusé" in res["error"] and why in res["error"], name
    assert sorted(os.listdir(banc)) == [".cache", "2026", "Mesures été", "notes", "日本語"]
    code, res = srv.post("/api/fs/mkdir", {"path": os.path.join(banc, "absent"), "name": "x"})
    assert code == 200 and res["ok"] is False and "Dossier introuvable" in res["error"]
    assert srv.post("/api/fs/mkdir", {"path": "relatif", "name": "x"})[1]["ok"] is False
    # Là où l'on ne peut pas écrire, la raison est dite — sauf pour qui a tous les droits, que rien n'arrête.
    if os.geteuid() != 0:
        os.chmod(banc, 0o555)
        try:
            code, res = srv.post("/api/fs/mkdir", {"path": banc, "name": "interdit"})
            assert code == 200 and res["ok"] is False and "Impossible de créer « interdit »" in res["error"]
        finally:
            os.chmod(banc, 0o755)
    # Comme tout ce qui écrit, la route exige le jeton ; et l'API ne connaît pas d'autre route sous /api/fs/.
    assert srv.request("POST", "/api/fs/mkdir", {"path": banc, "name": "sans jeton"}, token=False)[0] == 403
    assert not os.path.exists(os.path.join(banc, "sans jeton"))
    assert srv.get("/api/fs/autre")[0] == 404


def test_changer_de_workspace(srv):
    import subprocess, time
    from harness import BINARY, DEV_ARGS, free_port
    ws = srv.workspace
    other = os.path.join(srv.tmp, "autre banc")
    # Un nouveau workspace commence vide : les exemples s'y ajoutent à la demande.
    code, st = srv.post("/api/workspace/open", {"path": other, "create": True})
    assert code == 200 and st["workspace"] == other and st["projects"] == [] and st["active"] == ""
    assert st["recentWorkspaces"] == [ws]
    assert os.listdir(other) == []
    assert srv.post("/api/project/create", {"name": "Banc"})[0] == 200
    assert os.path.isfile(os.path.join(other, "Banc", "Main.vi.json")) and not os.path.exists(os.path.join(ws, "Banc"))
    assert read_json(srv.config) == {"workspace": other, "recent": [ws]}

    # Retour au premier : rien n'y a changé.
    code, st = srv.post("/api/workspace/open", {"path": ws})
    assert code == 200 and len(st["projects"]) == 63 and st["recentWorkspaces"] == [other]
    assert read_json(srv.config) == {"workspace": ws, "recent": [other]}

    code, res = srv.post("/api/workspace/open", {"path": os.path.join(ws, "Demo")})
    assert code == 400 and res["error"].endswith("contient les projets : " + ws)      # le dossier d'un projet n'est pas un workspace
    assert srv.post("/api/workspace/open", {"path": os.path.join(srv.tmp, "absent")})[0] == 404
    assert srv.post("/api/workspace/open", {"path": ws, "create": True})[0] == 400    # existe déjà, et n'est pas vide
    assert srv.post("/api/workspace/open", {"path": "relatif", "create": True})[0] == 400
    assert srv.post("/api/workspace/open", {"path": ""})[0] == 400
    assert srv.get("/api/state")[1]["workspace"] == ws                                # les refus n'ont rien changé
    assert not os.path.exists("relatif")

    # Un workspace récent qui a disparu du disque n'est plus proposé.
    srv.post("/api/workspace/open", {"path": other})
    gone = os.path.join(srv.tmp, "parti")
    srv.post("/api/workspace/open", {"path": gone, "create": True})
    srv.post("/api/workspace/open", {"path": ws})
    assert srv.get("/api/state")[1]["recentWorkspaces"] == [gone, other]
    os.rmdir(gone)
    assert srv.get("/api/state")[1]["recentWorkspaces"] == [other]

    # Pas de changement pendant qu'un programme tourne.
    srv.post("/api/workspace/open", {"path": other})
    loop = {"id": "n1", "type": "while", "x": 0, "y": 0, "w": 240, "h": 160, "tunnels": [], "frames": [{
        "nodes": [{"id": "n2", "type": "const.bool", "x": 40, "y": 40, "props": {"value": False}}],
        "wires": [{"id": "w1", "from": ["n2", "out"], "to": ["n1", "stop"]}]}]}
    assert srv.post("/api/vi/save", {"project": "Banc", "vi": "Main", "data": vi([loop], [])})[0] == 200
    assert srv.post("/api/build", {"project": "Banc", "run": True})[1]["ok"]
    deadline = time.time() + 60
    while time.time() < deadline and srv.get("/api/job?since=0")[1]["phase"] != "run":
        time.sleep(0.05)
    for route, body in (("/api/workspace/open", {"path": ws}), ("/api/project/rename", {"project": "Banc", "newName": "B"}),
                        ("/api/project/delete", {"project": "Banc"})):
        code, res = srv.post(route, body)
        assert code == 409 and "Arrêtez d'abord" in res["error"], route
    srv.post("/api/job/stop", {})
    srv.wait_job()
    assert srv.post("/api/workspace/open", {"path": ws})[0] == 200

    # Relancé sans dossier, l'outil reprend le dernier workspace ouvert depuis l'éditeur ; ce dossier
    # disparu, il revient à ./workspace, où il installe les exemples.
    srv.post("/api/workspace/open", {"path": other})

    def launched_on(cwd):
        port = free_port()
        proc = subprocess.Popen([BINARY, "serve", "--port", str(port), "--no-browser"] + DEV_ARGS, cwd=cwd,
                                env=dict(os.environ, FILAIRE_CONFIG=srv.config), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            for _ in range(100):
                line = proc.stdout.readline()
                if "Workspace" in line:
                    return line.split(":", 1)[1].strip()
            raise AssertionError("pas de ligne Workspace")
        finally:
            proc.terminate()
            proc.wait(timeout=5)

    cwd = os.path.join(srv.tmp, "lancement")
    os.makedirs(cwd)
    assert launched_on(cwd) == other
    assert os.listdir(cwd) == []
    srv.post("/api/workspace/open", {"path": ws})
    import shutil
    shutil.rmtree(other)
    with open(srv.config, "w", encoding="utf-8") as f:
        json.dump({"workspace": other, "recent": []}, f)
    assert launched_on(cwd) == os.path.join(cwd, "workspace")
    assert "Demo" in os.listdir(os.path.join(cwd, "workspace"))


def test_ouvrir_un_dossier_dans_l_explorateur(tmp_path):
    import time
    log = tmp_path / "ouverts.txt"
    opener = tmp_path / "explorateur.sh"
    opener.write_text(f'#!/bin/sh\nprintf "%s\\n" "$1" >> "{log}"\n')
    opener.chmod(0o755)

    def opened(count):
        deadline = time.time() + 20
        while time.time() < deadline:
            lines = log.read_text().splitlines() if log.exists() else []
            if len(lines) >= count:
                return lines
            time.sleep(0.02)
        raise AssertionError("l'explorateur n'a pas été lancé")

    with Server(opener=str(opener)) as srv:
        ws = srv.workspace
        assert srv.post("/api/reveal", {"what": "project", "project": "Demo"})[1] == {"ok": True, "path": os.path.join(ws, "Demo")}
        assert opened(1) == [os.path.join(ws, "Demo")]
        # L'explorateur est lancé sans attendre : on laisse chaque lancement écrire sa ligne avant le
        # suivant, sans quoi leur ordre dans le journal dépendrait de la charge de la machine.
        assert srv.post("/api/reveal", {})[1]["path"] == ws
        assert opened(2)[1] == ws
        assert srv.post("/api/reveal", {"what": "trash"})[1]["path"] == os.path.join(ws, ".corbeille")
        assert opened(3)[2] == os.path.join(ws, ".corbeille")
        assert os.path.isdir(os.path.join(ws, ".corbeille"))                          # vide, elle s'ouvre quand même
        assert srv.post("/api/reveal", {"what": "project", "project": "Absent"})[0] == 404
        assert srv.post("/api/reveal", {"what": "project", "project": "../.."})[0] == 404
        assert srv.post("/api/reveal", {"what": "ailleurs"})[0] == 400
        assert len(opened(3)) == 3
        # Un nom de dossier plein de caractères que le shell interpréterait : il arrive tel quel.
        odd = "a b' $(x) ; \"c\""
        assert srv.post("/api/project/create", {"name": odd})[0] == 400              # les guillemets droits sont refusés dans un nom
        odd = "a b' $(x) ; c"
        assert srv.post("/api/project/create", {"name": odd})[0] == 200
        assert srv.post("/api/reveal", {"what": "project", "project": odd})[0] == 200
        assert opened(4)[3] == os.path.join(ws, odd)

    with Server(opener=str(tmp_path / "absent")) as srv:
        code, res = srv.post("/api/reveal", {})
        assert code == 500 and srv.workspace in res["error"]                          # le message donne au moins le chemin


# --- Tracé des fils (0.8) -----------------------------------------------------------------------

def test_trace_d_un_fil(srv):
    """Le tracé choisi d'un fil n'est que du dessin : le cœur le garde tel quel, le VI passe au
    format 8, et le code généré n'en dépend pas. Un tracé qui n'a pas la forme attendue est laissé
    de côté sans que le VI soit refusé."""
    path = os.path.join(srv.workspace, "Demo", "Main.vi.json")
    _, data = srv.get("/api/vi?project=Demo&vi=Main")
    code_before = srv.post("/api/codegen", {"project": "Demo", "vi": "Main", "overrides": {}})[1]["files"]
    assert read_json(path)["format"] == 4

    wire = data["diagram"]["wires"][0]
    wire["route"] = [40, -30, -20]
    assert srv.post("/api/vi/save", {"project": "Demo", "vi": "Main", "data": data})[0] == 200
    with open(path, encoding="utf-8") as f:
        text = f.read()
    assert text.startswith('{\n  "format": 8,\n')
    assert f'      {{"id": "{wire["id"]}", "from": ["n1", "out"], "to": ["n3", "n1"], "route": [40, -30, -20]}},\n' in text
    assert srv.get("/api/vi?project=Demo&vi=Main")[1]["diagram"]["wires"][0]["route"] == [40, -30, -20]
    assert srv.post("/api/check", {"project": "Demo", "overrides": {}})[1]["diagnostics"] == []
    assert srv.post("/api/codegen", {"project": "Demo", "vi": "Main", "overrides": {}})[1]["files"] == code_before
    # Un VI en cours d'édition, pas encore enregistré, se vérifie avec ses tracés.
    assert srv.post("/api/check", {"project": "Demo", "overrides": {"Main": data}})[1]["diagnostics"] == []

    # Les cotes sont des entiers : elles sont arrondies.
    wire["route"] = [10.4, 7.6, -3]
    srv.post("/api/vi/save", {"project": "Demo", "vi": "Main", "data": data})
    assert read_json(path)["diagram"]["wires"][0]["route"] == [10, 8, -3]

    # Nombre pair de cotes, autre chose qu'une liste de nombres, cote démesurée, tracé trop long.
    for bad in ([10, 20], [], "x", {"a": 1}, [1e9], [1, None, 3], [1, "2", 3], list(range(33))):
        wire["route"] = bad
        assert srv.post("/api/vi/save", {"project": "Demo", "vi": "Main", "data": data})[0] == 200, bad
        saved = read_json(path)
        assert "route" not in saved["diagram"]["wires"][0] and saved["format"] == 4, bad
    wire["route"] = list(range(31))
    srv.post("/api/vi/save", {"project": "Demo", "vi": "Main", "data": data})
    assert read_json(path)["diagram"]["wires"][0]["route"] == list(range(31))

    # Dans le cadre d'une structure aussi ; un seul fil tracé suffit à faire du VI un format 8.
    loops = os.path.join(srv.workspace, "DemoBoucles", "Main.vi.json")
    _, data = srv.get("/api/vi?project=DemoBoucles&vi=Main")
    loop = next(n for n in data["diagram"]["nodes"] if n.get("frames"))
    loop["frames"][0]["wires"][0]["route"] = [25]
    assert srv.post("/api/vi/save", {"project": "DemoBoucles", "vi": "Main", "data": data})[0] == 200
    saved = read_json(loops)
    assert saved["format"] == 8
    assert next(n for n in saved["diagram"]["nodes"] if n["id"] == loop["id"])["frames"][0]["wires"][0]["route"] == [25]
    assert srv.post("/api/build", {"project": "DemoBoucles", "run": True})[1]["ok"]
    st, entries = srv.wait_job()
    assert st["ok"] and "Montée conforme" in "".join(e["t"] for e in entries)
