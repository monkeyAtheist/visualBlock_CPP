"""Les entrées qui attendent un chemin du disque : celles des blocs qui le déclarent (« path » : un fichier à ouvrir, un
fichier à écrire, un dossier, l'un ou l'autre ; « files » : les sortes de fichiers proposées), et les entrées d'un VI
dont la valeur y va — directement, par un tunnel d'entrée, par l'entrée d'un sous-VI. Le cœur les rend avec le catalogue
et avec l'interface du VI ; l'éditeur offre alors de parcourir le disque à la constante ou à la commande qui nourrit
l'entrée (tests/test_ui_chemins.py). Le code généré n'en dépend pas.

    python3 -m pytest tests/test_chemins.py
"""
import os
import re
import shutil
import subprocess

import pytest

from harness import ROOT, Server
from test_core import make_project, node, wire
from test_structures import struct
from test_variables import const, rd, show, var

TEXTE = ["Fichiers texte|*.txt;*.csv;*.tsv;*.log;*.dat"]
INI = ["Fichiers INI|*.ini;*.cfg"]
JSON = ["Fichiers JSON|*.json"]

# Les entrées du catalogue qui attendent un chemin : « bloc.broche » -> (sorte de chemin, sortes de fichiers).
ATTENDU = {
    # Un fichier qui existe.
    "file.read.p": ("open", TEXTE), "file.read_lines.p": ("open", TEXTE), "file.size.p": ("open", None), "file.copy.from": ("open", None),
    "ini.read.p": ("open", INI), "ini.sections.p": ("open", INI), "ini.keys.p": ("open", INI), "ini.remove_key.p": ("open", INI),
    "ini.remove_section.p": ("open", INI),
    "json.read.p": ("open", JSON), "json.keys.p": ("open", JSON), "json.examine.p": ("open", JSON), "json.remove.p": ("open", JSON),
    "image.read.path": ("open", ["Images|*.png;*.bmp;*.jpg;*.jpeg"]), "video.open.path": ("open", ["Vidéos|*.avi;*.mp4;*.mov;*.wmv"]),
    "sound.read.path": ("open", ["Sons WAV|*.wav"]), "ssh.connection.key": ("open", None), "web.upload.path": ("open", None),
    "web.reply_file.path": ("open", None), "link.process_start_args.program": ("open", None),
    # Un fichier à écrire, qu'il existe ou non.
    "file.write.p": ("save", TEXTE), "file.write_lines.p": ("save", TEXTE), "file.append.p": ("save", TEXTE),
    "ini.write.p": ("save", INI), "json.write.p": ("save", JSON),
    "image.write.path": ("save", ["Image PNG|*.png", "Image JPEG|*.jpg;*.jpeg", "Image BMP|*.bmp"]),
    "video.create.path": ("save", ["Vidéo AVI|*.avi"]), "sound.write.path": ("save", ["Son WAV|*.wav"]),
    # Un dossier.
    "file.list.p": ("folder", None), "link.process_start.directory": ("folder", None), "link.process_start_args.directory": ("folder", None),
    "web.reply_folder.folder": ("folder", None), "system.disk.path": ("folder", None),
    # Un fichier ou un dossier, qu'il existe ou non.
    "file.mkdir.p": ("any", None), "path.absolute.p": ("any", None), "path.split.p": ("any", None), "path.with_ext.p": ("any", None),
    "file.exists.p": ("any", None), "file.delete.p": ("any", None), "file.move.from": ("any", None), "file.move.to": ("any", None),
    "file.copy.to": ("any", None), "ssh.upload.local": ("any", None), "ssh.download.local": ("any", None), "web.download.path": ("any", None),
}


def interface(tmp_path, vis, **kw):
    """Projet écrit sur disque, puis vérifié par le serveur : {VI: {nom d'entrée: (sorte de chemin, sortes de fichiers)}},
    et les diagnostics."""
    root = str(tmp_path / "ws")
    os.makedirs(root, exist_ok=True)
    make_project(root, vis, **kw)
    with Server(workspace=root) as srv:
        _, res = srv.post("/api/check", {"project": "P", "overrides": {}})
    found = {
        name: {t["name"]: ((t["path"], t.get("files")) if "path" in t else None) for t in vi["interface"]["inputs"]}
        for name, vi in res["vis"].items()
    }
    for vi in res["vis"].values():
        assert all("path" not in t and "files" not in t for t in vi["interface"]["outputs"])
    return found, res["diagnostics"]


def appel(vi, *pins):
    """VI principal : un appel du VI, chaque entrée reçoit une constante."""
    nodes = [node("n1", "subvi", 300, 40, vi=vi)]
    wires = []
    for k, (pin, typ, value) in enumerate(pins):
        nodes.append(const(f"c{k}", typ, value, 40, 40 + 40 * k))
        wires.append(wire(k + 1, (f"c{k}", "out"), ("n1", pin)))
    return nodes, wires


def test_le_catalogue_dit_quelles_entrees_attendent_un_chemin():
    """45 entrées de 42 blocs. Le bloc est transmis tel quel à l'éditeur, qui y lit « path » et « files » ; chaque sorte
    de fichiers s'écrit « Nom|motif;motif ». Ce qui n'est pas un chemin de cette machine n'est pas marqué."""
    with Server() as srv:
        _, res = srv.get("/api/blocks?project=Demo")
    found = {}
    for b in res["blocks"]:
        for p in b.get("inputs", []):
            if "path" not in p:
                assert "files" not in p, b["id"]
                continue
            assert p["type"] == "string", b["id"]
            files = p.get("files")
            found[b["id"] + "." + p["id"]] = (p["path"], [files] if isinstance(files, str) else files)
        assert all("path" not in p and "files" not in p for p in b.get("outputs", [])), b["id"]
    assert found == ATTENDU
    assert len(found) == 45 and len({key.rsplit(".", 1)[0] for key in found}) == 42
    for kind, files in found.values():
        assert kind in ("open", "save", "folder", "any")
        for f in files or []:
            assert re.fullmatch(r"[^|;]+\|\*\.[a-z0-9]+(;\*\.[a-z0-9]+)*", f), f
        assert not (kind == "folder" and files)
    # Un morceau de chemin, le chemin d'un fichier sur une autre machine, une commande, un port : rien à parcourir ici.
    by_id = {b["id"]: b for b in res["blocks"]}
    for bid, pin in (("path.join", "a"), ("ssh.upload", "remote"), ("ssh.download", "remote"), ("link.process_start", "command"), ("instrument.open", "address")):
        assert "path" not in next(p for p in by_id[bid]["inputs"] if p["id"] == pin), bid


def test_l_entree_d_un_vi_dont_la_valeur_est_un_chemin(tmp_path):
    """L'entrée d'un VI câblée à l'entrée « chemin » d'un bloc attend ce chemin ; de même à travers un tunnel d'entrée, et
    par l'entrée d'un sous-VI. Une valeur qu'un bloc a transformée n'est plus elle, un tableau qu'un tunnel indexe non
    plus ; une entrée qui n'est pas une chaîne n'attend pas de chemin."""
    lire = ([
        rd("n1", "v1", 20, 40), node("n2", "file.read", 160, 40), show("n3", 320, 40),
        rd("n4", "v2", 20, 120),
        struct("n5", "while", 140, 100, 420, 160, tunnels=[("t1", "in", 30)], frames=[(
            [node("n6", "image.read", 60, 20), const("n7", "bool", True, 300, 100)],
            [wire(1, ("n5", "t1"), ("n6", "path")), wire(2, ("n7", "out"), ("n5", "stop"))],
        )]),
        rd("n8", "v3", 20, 300), node("n9", "str.upper", 140, 300), node("n10", "file.read", 280, 300), show("n11", 420, 300),
        rd("n12", "v4", 20, 380),
        struct("n13", "for", 140, 360, 300, 120, tunnels=[("t1", "in", 30, "index")], frames=[(
            [node("n14", "file.read", 40, 20), show("n15", 180, 20)],
            [wire(3, ("n13", "t1"), ("n14", "p")), wire(4, ("n14", "out"), ("n15", "x"))],
        )]),
        rd("n16", "v5", 20, 520), show("n17", 160, 520),
    ], [
        wire(10, ("n1", "out"), ("n2", "p")), wire(11, ("n2", "out"), ("n3", "x")), wire(12, ("n4", "out"), ("n5", "t1")),
        wire(13, ("n8", "out"), ("n9", "s")), wire(14, ("n9", "out"), ("n10", "p")), wire(15, ("n10", "out"), ("n11", "x")),
        wire(16, ("n12", "out"), ("n13", "t1")), wire(17, ("n16", "out"), ("n17", "x")),
    ], [var("v1", "fichier", "string", "in", ""), var("v2", "photo", "string", "in", ""), var("v3", "brut", "string", "in", ""),
        var("v4", "liste", "string[]", "in", []), var("v5", "titre", "string", "in", "")])
    relais = ([rd("n1", "v1", 20, 40), node("n2", "subvi", 160, 40, vi="Lire"), rd("n3", "v2", 20, 120), node("n4", "file.list", 160, 120), show("n5", 320, 120)],
              [wire(1, ("n1", "out"), ("n2", "v1")), wire(2, ("n3", "out"), ("n4", "p")), wire(3, ("n4", "files"), ("n5", "x"))],
              [var("v1", "source", "string", "in", ""), var("v2", "où", "string", "in", "")])
    vis = {"Lire": lire, "Relais": relais, "Main": appel("Relais", ("v1", "string", "a.txt"), ("v2", "string", "."))}
    found, diags = interface(tmp_path, vis)
    assert [d for d in diags if d["severity"] == "error"] == []
    assert found["Lire"] == {"fichier": ("open", TEXTE), "photo": ("open", ["Images|*.png;*.bmp;*.jpg;*.jpeg"]), "brut": None, "liste": None, "titre": None}
    assert found["Relais"] == {"source": ("open", TEXTE), "où": ("folder", None)}
    assert found["Main"] == {}


def test_une_valeur_qui_nourrit_plusieurs_entrees(tmp_path):
    """La même valeur va à deux entrées : elle attend le chemin qui convient à l'une et à l'autre. Un fichier à lire et un
    fichier à écrire : un fichier à écrire, qui peut exister. Un dossier et autre chose, ou « l'un ou l'autre » et quoi
    que ce soit : l'un ou l'autre. Les sortes de fichiers s'ajoutent, sans doublon, dans l'ordre des rencontres."""
    vi = ([
        rd("n1", "v1", 20, 40), node("n2", "file.read", 160, 20), show("n3", 320, 20), const("n4", "string", "x", 20, 100), node("n5", "file.write", 160, 80),
        rd("n6", "v2", 20, 200), node("n7", "file.list", 160, 180), show("n8", 320, 180), node("n9", "file.size", 160, 260), show("n10", 320, 260),
        rd("n11", "v3", 20, 360), node("n12", "ini.sections", 160, 340), show("n13", 320, 340), node("n14", "json.keys", 160, 420), show("n15", 320, 420),
        node("n16", "ini.sections", 160, 500), show("n17", 320, 500),
        rd("n18", "v4", 20, 600), node("n19", "file.exists", 160, 580), show("n20", 320, 580), node("n21", "sound.read", 160, 660),
        rd("n22", "v5", 20, 760), node("n23", "file.read", 160, 740), show("n24", 320, 740), node("n25", "file.read_lines", 160, 820), show("n26", 320, 820),
    ], [
        wire(1, ("n1", "out"), ("n2", "p")), wire(2, ("n2", "out"), ("n3", "x")), wire(3, ("n1", "out"), ("n5", "p")), wire(4, ("n4", "out"), ("n5", "text")),
        wire(5, ("n6", "out"), ("n7", "p")), wire(6, ("n7", "files"), ("n8", "x")), wire(7, ("n6", "out"), ("n9", "p")), wire(8, ("n9", "out"), ("n10", "x")),
        wire(9, ("n11", "out"), ("n12", "p")), wire(10, ("n12", "out"), ("n13", "x")), wire(11, ("n11", "out"), ("n14", "p")), wire(12, ("n14", "out"), ("n15", "x")),
        wire(13, ("n11", "out"), ("n16", "p")), wire(14, ("n16", "out"), ("n17", "x")),
        wire(15, ("n18", "out"), ("n19", "p")), wire(16, ("n19", "file"), ("n20", "x")), wire(17, ("n18", "out"), ("n21", "path")),
        wire(18, ("n22", "out"), ("n23", "p")), wire(19, ("n23", "out"), ("n24", "x")), wire(20, ("n22", "out"), ("n25", "p")), wire(21, ("n25", "out"), ("n26", "x")),
    ], [var("v1", "lu puis écrit", "string", "in", ""), var("v2", "dossier ou fichier", "string", "in", ""), var("v3", "deux sortes", "string", "in", ""),
        var("v4", "existe et son", "string", "in", ""), var("v5", "deux fois le même", "string", "in", "")])
    found, diags = interface(tmp_path, {"Mélange": vi, "Main": appel("Mélange", ("v1", "string", "a.txt"))})
    assert [d for d in diags if d["severity"] == "error"] == [], diags
    assert found["Mélange"] == {
        "lu puis écrit": ("save", TEXTE),
        "dossier ou fichier": ("any", None),
        "deux sortes": ("open", INI + JSON),
        "existe et son": ("any", ["Sons WAV|*.wav"]),
        "deux fois le même": ("open", TEXTE),
    }


def test_un_bloc_du_projet_declare_un_chemin(tmp_path):
    """Un bloc du projet dit lui aussi qu'une entrée attend un chemin, et quelles sortes de fichiers. Une définition qui le
    dit mal est écartée, avec la raison."""
    def bloc(bid, pin, **more):
        return dict({"id": "banc." + bid, "name": bid, "category": "Banc", "inputs": [pin], "outputs": [{"id": "out", "name": "o", "type": "string"}], "expr": "$x"}, **more)
    lib = {"format": 1, "library": "banc", "blocks": [
        bloc("releve", {"id": "x", "name": "relevé", "type": "string", "path": "open", "files": ["Relevés|*.rel;*.csv", "Archives|*.zip", "Relevés|*.rel;*.csv"]}),
        bloc("sortie", {"id": "x", "name": "rapport", "type": "string", "path": "save", "files": "Rapports|*.pdf"}),
        bloc("ou", {"id": "x", "name": "où", "type": "string", "path": "folder"}),
        bloc("nombre", {"id": "x", "name": "x", "type": "i32", "path": "open"}, expr="std::to_string($x)"),
        bloc("tableau", {"id": "x", "name": "x", "type": "string[]", "path": "open"}, expr="$x[0]"),
        bloc("sorte", {"id": "x", "name": "x", "type": "string", "path": "ouvrir"}),
        bloc("seul", {"id": "x", "name": "x", "type": "string", "files": "Images|*.png"}),
        bloc("dossier", {"id": "x", "name": "x", "type": "string", "path": "folder", "files": "Images|*.png"}),
        bloc("motif", {"id": "x", "name": "x", "type": "string", "path": "open", "files": "*.png"}),
        bloc("vide", {"id": "x", "name": "x", "type": "string", "path": "open", "files": []}),
        bloc("nom", {"id": "x", "name": "x", "type": "string", "path": "open", "files": ["|*.png"]}),
        bloc("trou", {"id": "x", "name": "x", "type": "string", "path": "open", "files": "Images|*.png;;*.jpg"}),
        bloc("chiffre", {"id": "x", "name": "x", "type": "string", "path": "open", "files": [3]}),
        {"id": "banc.dehors", "name": "dehors", "category": "Banc", "outputs": [{"id": "out", "name": "o", "type": "string", "path": "open"}], "expr": "std::string()"},
    ]}
    vi = ([
        rd("n1", "v1", 20, 40), node("n2", "banc.releve", 160, 40), show("n3", 320, 40),
        rd("n4", "v2", 20, 120), node("n5", "banc.sortie", 160, 120), show("n6", 320, 120),
        rd("n7", "v3", 20, 200), node("n8", "banc.ou", 160, 200), show("n9", 320, 200),
    ], [
        wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n3", "x")), wire(3, ("n4", "out"), ("n5", "x")), wire(4, ("n5", "out"), ("n6", "x")),
        wire(5, ("n7", "out"), ("n8", "x")), wire(6, ("n8", "out"), ("n9", "x")),
    ], [var("v1", "relevé", "string", "in", ""), var("v2", "rapport", "string", "in", ""), var("v3", "où", "string", "in", "")])
    found, diags = interface(tmp_path, {"Banc": vi, "Main": appel("Banc", ("v1", "string", "a.rel"))}, blocs={"banc.blocks.json": lib})
    assert found["Banc"] == {"relevé": ("open", ["Relevés|*.rel;*.csv", "Archives|*.zip"]), "rapport": ("save", ["Rapports|*.pdf"]), "où": ("folder", None)}
    messages = [d["message"] for d in diags]
    pre = "blocs/banc.blocks.json : bloc "
    chaine = "« path » ne vaut que pour une entrée de type chaîne"
    assert pre + f"« banc.nombre » ignoré — {chaine} (« x »)" in messages
    assert pre + f"« banc.tableau » ignoré — {chaine} (« x »)" in messages
    assert pre + f"« banc.dehors » ignoré — {chaine} (« out »)" in messages
    assert pre + "« banc.sorte » ignoré — « path » vaut « open », « save », « folder » ou « any » (broche « x »)" in messages
    seul = "« files » ne vaut qu'avec « path », pour un fichier (broche « x »)"
    assert pre + f"« banc.seul » ignoré — {seul}" in messages and pre + f"« banc.dossier » ignoré — {seul}" in messages
    forme = "« files » attend des sortes de fichiers écrites « Nom|*.ext;*.ext » (broche « x »)"
    for bid in ("motif", "nom", "trou", "chiffre"):
        assert pre + f"« banc.{bid} » ignoré — {forme}" in messages, bid
    assert pre + "« banc.vide » ignoré — « files » attend au moins une sorte de fichiers (broche « x »)" in messages
    assert [d for d in diags if d["severity"] == "error"] == []


def test_l_editeur_suit_la_valeur_jusqu_aux_entrees():
    """L'éditeur refait le chemin de son côté, sur le diagramme que l'on modifie (web/js/paths.js) : d'une constante ou
    d'une variable jusqu'aux entrées, par les tunnels et les sous-VI, avec la même règle que le cœur quand une valeur
    nourrit plusieurs entrées. Le navigateur de fichiers, lui, découpe les chemins de la machine (web/js/filebrowser.js) :
    ceux de Windows — lecteurs, partages du réseau, casse — sont essayés ici, faute de les rencontrer sous Linux. Le travail
    est fait par tests/chemins.test.mjs, sous Node."""
    if not shutil.which("node"):
        pytest.skip("Node.js absent")
    r = subprocess.run(["node", "tests/chemins.test.mjs"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    last = r.stdout.strip().splitlines()[-1]
    assert last.startswith("chemins : ") and last.endswith(" contrôles, réunion, constantes, tunnels, sous-VI, variables, sortes de fichiers, chemins de Windows"), last
