"""Entiers en hexadécimal et en binaire (0.11).

Une constante entière, une variable entière (d'un VI ou du projet) peut s'afficher en hexadécimal
(0x0FFF) ou en binaire (0b0101_1010) : dans l'éditeur, dans le code C++ généré, et à la fin du
programme pour une sortie du VI principal. Un entier se saisit dans l'une ou l'autre base, au clavier
comme en option du programme. Un VI dont une variable a une base est au format 11.

    python3 -m pytest tests/test_bases.py
"""
import json
import os

from harness import Server
from test_arrays import strict
from test_console import run_with_input
from test_core import cli, make_project, node, program_output, run_project, wire
from test_structures import generated
from test_variables import const, rd, show, var, wr


def based(v, base):
    return dict(v, base=base)


def test_constantes_variables_et_sorties_dans_leur_base(tmp_path):
    vis = {"Main": ([
        node("n1", "const.i32", 20, 20, value=255, base="hex"), show("n2", 300, 20),
        node("n3", "const.i32", 20, 60, value=-1, base="hex"), show("n4", 300, 60),
        node("n5", "const.i32", 20, 100, value=90, base="bin"), show("n6", 300, 100),
        node("n7", "const.i32_array", 20, 140, value=[1, 255], base="hex"), show("n8", 300, 140),
        node("n9", "const.i32", 20, 180, value=7, base="octal"), show("n10", 300, 180),     # base inconnue : décimal
        rd("n11", "v1", 20, 220), wr("n12", "v2", 200, 220),
        rd("n13", "v3", 20, 260), show("n14", 300, 260),
        node("n15", "const.i32_array", 20, 300, value=[1, 2]), wr("n16", "v4", 200, 300),
    ], [
        wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n4", "x")), wire(3, ("n5", "out"), ("n6", "x")),
        wire(4, ("n7", "out"), ("n8", "x")), wire(5, ("n9", "out"), ("n10", "x")), wire(6, ("n11", "out"), ("n12", "in")),
        wire(7, ("n13", "out"), ("n14", "x")), wire(8, ("n15", "out"), ("n16", "in")),
    ], [
        based(var("v1", "masque", "i32", "in", 16), "hex"),
        based(var("v2", "résultat", "i32", "out"), "hex"),
        based(var("v3", "motif", "i32", "local", 5), "bin"),
        based(var("v4", "liste", "i32[]", "out"), "bin"),
        based(var("v5", "gain", "f64", "local", 2.5), "hex"),      # un flottant n'a pas de base
    ])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    # « Afficher » écrit en décimal ; les sorties du VI principal, dans leur base.
    assert program_output(out) == ["255", "-1", "90", "[1, 255]", "7", "5", "résultat = 0x10", "liste = [0b0001, 0b0010]"]
    cpp = generated(d)
    # Une constante simple se recopie là où elle sert ; un tableau a sa variable.
    for literal in ("flrt::print(0xFF);", "flrt::print(static_cast<int32_t>(0xFFFFFFFFu));", "flrt::print(0b0101'1010);",
                    "= std::vector<int32_t>{0x01, 0xFF};", "flrt::print(7);", "int32_t motif = 0b0101;"):
        assert literal in cpp, literal
    main = open(os.path.join(d, "build", "gen", "main.cpp"), encoding="utf-8").read()
    assert 'args.get_i32("masque", 0x10)' in main
    assert 'flrt::show_based("résultat", resultat, 16);' in main and 'flrt::show_based("liste", liste, 2);' in main
    strict(d)

    # Les options du programme se donnent dans l'une ou l'autre base ; l'aide montre la valeur initiale dans la sienne.
    for arg, shown in (("--masque=0b1_0000_0000", "0x0100"), ("--masque=-0x10", "0xFFFFFFF0"), ("--masque=4095", "0x0FFF")):
        code, out = cli("run", d, "--", arg)
        assert code == 0, out
        assert program_output(out)[-2] == f"résultat = {shown}"
    code, out = cli("run", d, "--", "--help")
    assert "  --masque   masque (entier (I32), défaut : 0x10)" in out
    code, out = cli("run", d, "--", "--masque=0x1_0000_0000")
    assert code == 2 and "--masque" in out and "entier 32 bits attendu" in out


def test_globale_en_base(tmp_path):
    globals_ = [
        {"id": "g1", "name": "tout à un", "type": "i32", "default": -1, "const": True, "base": "hex"},
        {"id": "g2", "name": "registre", "type": "i32", "default": 10, "base": "bin"},
    ]
    vis = {"Main": ([rd("n1", "g1", 20, 20), show("n2", 300, 20), rd("n3", "g2", 20, 60), show("n4", 300, 60)],
                    [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n4", "x"))])}
    code, out, d = run_project(tmp_path, vis, globals=globals_)
    assert code == 0, out
    assert program_output(out) == ["-1", "10"]
    header = open(os.path.join(d, "build", "gen", "fl_globals.h"), encoding="utf-8").read()
    assert "inline constexpr int32_t tout_a_un = static_cast<int32_t>(0xFFFFFFFFu);" in header
    source = open(os.path.join(d, "build", "gen", "fl_globals.cpp"), encoding="utf-8").read()
    assert "int32_t registre = 0b1010;" in source
    strict(d)


def test_demander_un_entier_en_hexadecimal(tmp_path):
    vis = {"Main": ([node("n1", "console.ask_i32", 20, 20), show("n2", 300, 20), node("n3", "console.ask_i32", 20, 60), show("n4", 300, 60)],
                    [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n4", "x"))])}
    d = make_project(str(tmp_path), vis)
    code, out = run_with_input(d, "0x\n0x1F\n-0b11\n")
    assert code == 0, out
    assert program_output(out) == ["Un nombre entier est attendu, par exemple 12, -3 ou 0x1F.", "31", "-3"]


def test_format_11_et_globals_json_au_format_2():
    with Server() as srv:
        assert srv.post("/api/project/create", {"name": "Bases"})[0] == 200
        data = {"format": 1, "description": "", "variables": [
            {"id": "v1", "name": "masque", "type": "i32", "scope": "in", "default": 255, "base": "hex"},
            {"id": "v2", "name": "gain", "type": "f64", "scope": "local", "base": "hex"},
            {"id": "v3", "name": "mot", "type": "i32[]", "scope": "out", "base": "octal"},
        ], "diagram": {"nodes": [], "wires": []}}
        assert srv.post("/api/vi/save", {"project": "Bases", "vi": "Main", "data": data})[0] == 200
        saved = json.load(open(os.path.join(srv.workspace, "Bases", "Main.vi.json"), encoding="utf-8"))
        assert saved["format"] == 11
        assert [v.get("base") for v in saved["variables"]] == ["hex", None, None]    # un flottant, une base inconnue : rien

        # Sans base, le format redescend.
        data["variables"][0].pop("base")
        assert srv.post("/api/vi/save", {"project": "Bases", "vi": "Main", "data": data})[0] == 200
        saved = json.load(open(os.path.join(srv.workspace, "Bases", "Main.vi.json"), encoding="utf-8"))
        assert saved["format"] == 4

        dedicated = os.path.join(srv.workspace, "Bases", "globals.json")
        globals_ = [{"id": "g1", "name": "registre", "type": "i32", "default": 3, "base": "bin"}]
        assert srv.post("/api/project/globals", {"project": "Bases", "globals": globals_})[0] == 200
        assert open(dedicated, encoding="utf-8").read() == (
            '{\n  "format": 2,\n  "variables": [\n'
            '    {"id": "g1", "name": "registre", "type": "i32", "default": 3, "base": "bin"}\n'
            '  ]\n}\n')
        code, res = srv.post("/api/project/globals", {"project": "Bases", "globals": [dict(globals_[0], base="octal")]})
        assert code == 400 and "« base » vaut hex ou bin" in res["error"]
        assert srv.post("/api/project/globals", {"project": "Bases", "globals": [dict(globals_[0], base="")]})[0] == 200
        assert json.load(open(dedicated, encoding="utf-8"))["format"] == 1
