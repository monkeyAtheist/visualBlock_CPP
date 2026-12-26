"""Les instruments dans les VI (0.30) : la famille Instruments, le type « session d'instrument », le code
généré et son programme, contre un instrument simulé sur la boucle locale (faux_instrument.py).

    python3 -m pytest tests/test_instrument_vi.py
"""
import os
import shutil
import subprocess
import time

import pytest

from faux_instrument import FauxInstrument
from harness import ROOT
from test_arrays import run_exe, strict
from test_core import check, cli, make_project, node, program_output, run_project, wire
from test_structures import generated
from test_taches import task
from test_time_errors import attempt, frame
from test_variables import const, rd, show, var, wr

RESOURCES = os.path.join(ROOT, "resources")


def ouvrir(nid, port, x=0, y=0, **props):
    """« Ouvrir l'instrument » sur le faux instrument."""
    return node(nid, "instrument.open", x, y, transport="tcp", resource="127.0.0.1", port=port, **props)


def chaine(nodes, links):
    """Les nœuds, et les fils qui les relient : (source, broche) -> (destination, broche)."""
    return nodes, [wire(i, src, dst) for i, (src, dst) in enumerate(links)]


def scpi(command):
    """Un instrument SCPI très simple."""
    if command == b"*IDN?":
        return b"FILAIRE,SIMULATEUR,1,0.30\n"
    if command == b"MEAS:VOLT:DC?":
        return b"+3.29871E+00\r\n"
    return None


# --- un VI qui parle à un instrument ------------------------------------------------------------

def test_vi_tcp_ecrire_interroger_fermer(tmp_path):
    """Écrire, interroger (la réponse arrive sans sa terminaison, CR LF compris), convertir, fermer ; le
    projet généré amène la liaison et ses bibliothèques, et se compile sans avertissement."""
    with FauxInstrument(scpi) as inst:
        main = chaine([ouvrir("open", inst.port), node("conf", "instrument.write", 200, 0, preset="CONF:VOLT:DC 10"),
                       node("idn", "instrument.query", 400, 0, preset="*IDN?"), node("meas", "instrument.query", 600, 0, preset="MEAS:VOLT:DC?"),
                       node("num", "str.to_num", 800, 100), node("close", "instrument.close", 800, 0), show("p1", 600, 150), show("p2", 1000, 100)],
                      [(("open", "out"), ("conf", "session")), (("conf", "out"), ("idn", "session")), (("idn", "out"), ("meas", "session")),
                       (("meas", "out"), ("close", "session")), (("idn", "response"), ("p1", "x")), (("meas", "response"), ("num", "s")),
                       (("num", "out"), ("p2", "x"))])
        code, out, d = run_project(tmp_path, {"Main": main})
        assert code == 0, out
        assert program_output(out) == ["FILAIRE,SIMULATEUR,1,0.30", "3.29871"]
        time.sleep(0.3)
        assert inst.commands == [b"CONF:VOLT:DC 10", b"*IDN?", b"MEAS:VOLT:DC?"]
        assert inst.closed == 1   # « Fermer l'instrument » a fermé la connexion
    gen = os.path.join(d, "build", "gen")
    for name in ("fl_instrument.h", "fl_instrument_session.h", "instrument_transport.h", "instrument_transport.cpp"):
        assert os.path.exists(os.path.join(gen, name)), name
    cmake = open(os.path.join(gen, "CMakeLists.txt"), encoding="utf-8").read()
    assert "instrument_transport.cpp" in cmake and "ws2_32" in cmake and "${CMAKE_DL_LIBS}" in cmake
    cpp = generated(d)
    assert '#include "fl_instrument.h"' in cpp
    assert 'flrt::instrument_open(flrt::instrument_config(std::string("tcp"), std::string("127.0.0.1"), std::string(""), ' in cpp
    assert 'flrt::instrument_query(write_conf_out, flrt::instrument_command(std::string(""), std::string("*IDN?")), true, ' in cpp
    strict(d)


def test_un_projet_sans_instrument_n_amene_pas_la_liaison(tmp_path):
    code, out, d = run_project(tmp_path, {"Main": ([const("c", "string", "rien", 0, 0), show("p", 150, 0)], [wire(1, ("c", "out"), ("p", "x"))])})
    assert code == 0, out
    gen = os.path.join(d, "build", "gen")
    assert not os.path.exists(os.path.join(gen, "instrument_transport.cpp"))
    assert "ws2_32" not in open(os.path.join(gen, "CMakeLists.txt"), encoding="utf-8").read()


def test_commande_cablee_et_terminaison(tmp_path):
    """Une commande câblée remplace celle des propriétés ; la terminaison ne s'ajoute pas deux fois ;
    sans « terminaison », la commande part telle quelle."""
    with FauxInstrument(lambda c: None) as inst:
        main = chaine([ouvrir("open", inst.port), const("c1", "string", "VOLT 1.5\n", 0, 100),
                       node("w1", "instrument.write", 200, 0, preset="ignorée"), node("w2", "instrument.write", 400, 0, preset="OUTP ON"),
                       const("c2", "string", "*CLS\n", 400, 100), const("no", "bool", False, 400, 150),
                       node("w3", "instrument.write", 600, 0)],
                      [(("open", "out"), ("w1", "session")), (("c1", "out"), ("w1", "command")), (("w1", "out"), ("w2", "session")),
                       (("w2", "out"), ("w3", "session")), (("c2", "out"), ("w3", "command")), (("no", "out"), ("w3", "append"))])
        code, out, _ = run_project(tmp_path, {"Main": main})
        assert code == 0, out
        time.sleep(0.3)
        assert inst.commands == [b"VOLT 1.5", b"OUTP ON", b"*CLS"]


def test_types_et_broches(tmp_path):
    """Une chaîne ne va pas sur une session ; une session ne va pas sur un bloc générique ; une session ne
    forme pas de tableau."""
    code, out = check(tmp_path, {"Main": ([const("s", "string", "COM3", 0, 0), node("close", "instrument.close", 150, 0)],
                                          [wire(1, ("s", "out"), ("close", "session"))])})
    assert code == 1 and "session d'instrument" in out, out
    code, out = check(tmp_path, {"Main": ([ouvrir("open", 5025), show("p", 200, 0)], [wire(1, ("open", "out"), ("p", "x"))])}, name="G")
    assert code == 1 and "« Afficher » ne prend pas de session d'instrument" in out, out


def test_sous_vi_variable_et_globale_de_type_session(tmp_path):
    """Une session passe en entrée et en sortie d'un sous-VI, dans une variable locale et dans une
    variable globale : ce sont des copies de la même poignée."""
    with FauxInstrument(scpi) as inst:
        child = ([rd("in", "s", 0, 0), node("q", "instrument.query", 200, 0, preset="*IDN?"), wr("so", "o", 420, 0), wr("ro", "r", 420, 100)],
                 [wire(0, ("in", "out"), ("q", "session")), wire(1, ("q", "out"), ("so", "in")), wire(2, ("q", "response"), ("ro", "in"))],
                 [var("s", "Session", "instrument_session", "in"), var("o", "Session suivante", "instrument_session", "out"),
                  var("r", "Réponse", "string", "out")])
        main = ([ouvrir("open", inst.port), wr("g1", "gs", 150, 100), rd("g2", "gs", 150, 200), node("call", "subvi", 300, 200, vi="Identifier"),
                 show("p", 520, 250), node("close", "instrument.close", 520, 200)],
                [wire(0, ("open", "out"), ("g1", "in")), wire(1, ("g2", "out"), ("call", "s")), wire(2, ("call", "r"), ("p", "x")),
                 wire(3, ("call", "o"), ("close", "session"))])
        globals_ = [{"id": "gs", "name": "banc", "type": "instrument_session"}]
        d = make_project(str(tmp_path), {"Main": main, "Identifier": child}, globals=globals_)
        code, out = cli("run", d)
        assert code == 0, out
        assert program_output(out) == ["FILAIRE,SIMULATEUR,1,0.30"]
    header = generated(d, "vi_Identifier.h")
    assert '#include "fl_instrument_session.h"' in header and "const flrt::InstrumentSession& " in header
    assert "flrt::InstrumentSession banc;" in generated(d, "fl_globals.cpp")
    strict(d)


def test_reglages_cables(tmp_path):
    """« Ouvrir (réglages câblés) » : liaison, adresse et port viennent de fils."""
    with FauxInstrument(scpi) as inst:
        main = chaine([const("t", "string", "tcp", 0, 0), const("a", "string", "127.0.0.1", 0, 50), const("p", "i32", inst.port, 0, 100),
                       node("open", "instrument.open_dynamic", 200, 0), node("q", "instrument.query", 450, 0, preset="*IDN?"), show("s", 650, 0)],
                      [(("t", "out"), ("open", "transport")), (("a", "out"), ("open", "address")), (("p", "out"), ("open", "port")),
                       (("open", "out"), ("q", "session")), (("q", "response"), ("s", "x"))])
        code, out, d = run_project(tmp_path, {"Main": main})
        assert code == 0, out
        assert program_output(out) == ["FILAIRE,SIMULATEUR,1,0.30"]
    strict(d)


def test_erreurs_de_session(tmp_path):
    """Une session jamais ouverte (une variable qui n'a rien reçu), un port qui refuse la connexion : une
    erreur de code −7 qui le dit."""
    main = ([rd("r", "s", 0, 0), node("q", "instrument.query", 200, 0, preset="*IDN?")], [wire(1, ("r", "out"), ("q", "session"))],
            [var("s", "banc", "instrument_session")])
    code, out, _ = run_project(tmp_path, {"Main": main})
    assert code != 0 and "Erreur -7" in out and "session d'instrument jamais ouverte" in out, out
    code, out, _ = run_project(tmp_path, {"Main": chaine([ouvrir("open", 1, timeout=500), node("close", "instrument.close", 200, 0)],
                                                          [(("open", "out"), ("close", "session"))])}, name="Refus")
    assert code != 0 and "ouverture de l'instrument « 127.0.0.1:1 » impossible" in out, out


def test_delai_depasse_la_session_reste_ouverte(tmp_path):
    """Un instrument qui répond en retard : la question échoue (−7, attrapée), la session reste ouverte,
    et la réponse en retard, attendue puis jetée, n'est pas prise pour celle de la question suivante."""
    def lent(command):
        if command == b"LENT?":
            return [(0.45, b"en retard\n")]
        return scpi(command)

    with FauxInstrument(lent) as inst:
        body = frame([node("q1", "instrument.query", 120, 40, preset="LENT?")],
                     [wire(10, ("tr", "t1"), ("q1", "session")), wire(11, ("q1", "out"), ("tr", "t2"))])
        handler = frame([show("e", 150, 100)], [wire(20, ("tr", "code"), ("e", "x")), wire(21, ("tr", "t1"), ("tr", "t2"))])
        tr = attempt("tr", 200, 0, 420, 220, body, handler, tunnels=[("t1", "in", 60), ("t2", "out", 60)])
        main = ([ouvrir("open", inst.port, timeout=300), tr, node("ok", "instrument.is_open", 700, 0),
                 node("q2", "instrument.query", 900, 0, preset="*IDN?"), show("p1", 900, 150), show("p2", 1100, 100)],
                [wire(1, ("open", "out"), ("tr", "t1")), wire(2, ("tr", "t2"), ("ok", "session")), wire(3, ("ok", "out"), ("q2", "session")),
                 wire(4, ("ok", "open"), ("p1", "x")), wire(5, ("q2", "response"), ("p2", "x"))])
        code, out, _ = run_project(tmp_path, {"Main": main})
        assert code == 0, out
        assert program_output(out) == ["-7", "true", "FILAIRE,SIMULATEUR,1,0.30"]


def test_bloc_binaire_en_nombres(tmp_path):
    """Une trace en bloc binaire IEEE 488.2, dont les octets contiennent des fins de ligne, lue puis
    convertie : u8, et i16 poids faible en tête."""
    samples = bytes([0, 10, 13, 255, 128, 1])

    def osc(command):
        if command == b":WAV:DATA?":
            return b"#16" + samples + b"\n"
        return None

    with FauxInstrument(osc) as inst:
        main = chaine([ouvrir("open", inst.port), node("q", "instrument.query_block", 200, 0, preset=":WAV:DATA?"),
                       node("u8", "instrument.bytes_to_numbers", 450, 0), node("i16", "instrument.bytes_to_numbers", 450, 100, format="i16"),
                       show("p1", 650, 0), show("p2", 650, 100)],
                      [(("open", "out"), ("q", "session")), (("q", "data"), ("u8", "bytes")), (("q", "data"), ("i16", "bytes")),
                       (("u8", "out"), ("p1", "x")), (("i16", "out"), ("p2", "x"))])
        code, out, d = run_project(tmp_path, {"Main": main})
        assert code == 0, out
        assert program_output(out) == ["[0, 10, 13, 255, 128, 1]", "[2560, -243, 384]"]
    strict(d)


def test_deux_taches_une_session(tmp_path):
    """Deux tâches interrogent le même instrument par la même session : chaque question et sa réponse se
    suivent sans que l'autre tâche s'intercale."""
    def echo(command):
        if command.startswith(b"ECHO? "):
            return [(0.002, command[6:] + b"\n")]
        return None

    def boucle(nid, prefix, x):
        inner = [node(nid + "f", "str.concat", 40, 40), const(nid + "c", "string", prefix, 0, 80), node(nid + "s", "str.from_num", 0, 120),
                 node(nid + "q", "instrument.query", 200, 40), node(nid + "e", "cmp.eq", 400, 40), node(nid + "a", "bool.and", 520, 40)]
        wires = [wire(nid + "1", (nid + "c", "out"), (nid + "f", "a")), wire(nid + "2", (nid + "s", "out"), (nid + "f", "b")),
                 wire(nid + "3", (nid, "i"), (nid + "s", "x")), wire(nid + "4", (nid, "t1"), (nid + "q", "session")),
                 wire(nid + "5", (nid + "f", "out"), (nid + "q", "command")), wire(nid + "6", (nid + "q", "response"), (nid + "e", "x")),
                 wire(nid + "7", (nid + "s", "out"), (nid + "e", "y")), wire(nid + "8", (nid, "t2"), (nid + "a", "x")),
                 wire(nid + "9", (nid + "e", "out"), (nid + "a", "y")), wire(nid + "0", (nid + "a", "out"), (nid, "t2"))]
        return {"id": nid, "type": "for", "x": x, "y": 20, "w": 640, "h": 200,
                "tunnels": [{"id": "t1", "kind": "in", "y": 40}, {"id": "t2", "kind": "shift", "y": 100}],
                "frames": [{"nodes": inner, "wires": wires}]}

    with FauxInstrument(echo) as inst:
        def tache(tid, prefix, x):
            loop = boucle(tid + "l", prefix, 20)
            return task(tid, x, 0, 720, 260, [loop, const(tid + "n", "i32", 40, 0, 0), const(tid + "v", "bool", True, 0, 40)],
                        [wire(tid + "a", (tid, "t1"), (tid + "l", "t1")), wire(tid + "b", (tid + "n", "out"), (tid + "l", "n")),
                         wire(tid + "c", (tid + "v", "out"), (tid + "l", "t2")), wire(tid + "d", (tid + "l", "t2"), (tid, "t2"))],
                        tunnels=[("t1", "in", 40), ("t2", "out", 100)])
        main = ([ouvrir("open", inst.port), tache("ta", "ECHO? ", 200), tache("tb", "ECHO? ", 1000), show("pa", 1800, 0), show("pb", 1800, 100)],
                [wire(1, ("open", "out"), ("ta", "t1")), wire(2, ("open", "out"), ("tb", "t1")), wire(3, ("ta", "t2"), ("pa", "x")),
                 wire(4, ("tb", "t2"), ("pb", "x"))])
        code, out, d = run_project(tmp_path, {"Main": main})
        assert code == 0, out
        assert program_output(out) == ["true", "true"]
        assert len(inst.commands) == 80
    strict(d)


def test_ports_serie_et_ressources_visa(tmp_path):
    """« Ports série » rend une liste (peut-être vide) ; « Ressources VISA », sans VISA installé, une
    erreur −7 qui le dit."""
    main = chaine([node("ports", "instrument.serial_ports", 0, 0), node("n", "arr.size", 200, 0), show("p", 350, 0)],
                  [(("ports", "out"), ("n", "a")), (("n", "out"), ("p", "x"))])
    code, out, _ = run_project(tmp_path, {"Main": main})
    assert code == 0 and program_output(out)[0].isdigit(), out
    main = chaine([node("visa", "instrument.visa_resources", 0, 0), show("v", 200, 0)], [(("visa", "out"), ("v", "x"))])
    code, out, _ = run_project(tmp_path, {"Main": main}, name="Visa")
    assert code != 0 and "VISA introuvable" in out, out


# --- le runtime seul, compilé à part ------------------------------------------------------------

BANC = r"""
#include "fl_instrument.h"
#include <cstdio>
#include <cstdlib>
#include <string>

#define VERIFIE(c) do { if (!(c)) { std::printf("échec ligne %d : %s\n", __LINE__, #c); return 1; } } while (0)

int main(int argc, char** argv)
{
    using namespace flrt;
    if (argc < 2) return 2;
    const int port = std::atoi(argv[1]);
    auto config = instrument_config("tcp", "127.0.0.1", "", port, 115200, 8, 1, "none", "none", true, true, 300, "\n", "\n", true);
    InstrumentSession a = instrument_open(config, "banc");
    InstrumentSession alias = a;
    VERIFIE(instrument_query(a, "MULTI?", true, "banc") == "un");        // les lignes vides devant sont sautées (skipEmpty)
    VERIFIE(instrument_read(a, "banc") == "deux");                      // la ligne suivante, sans rien envoyer
    VERIFIE(instrument_ack(a, "WMW0", true, "banc").empty());            // l'acquittement vide du FY6900
    VERIFIE(instrument_query_block(a, "BLOC?", true, "banc") == std::string("A\nB\0C", 5));
    VERIFIE(instrument_query_block(a, "INDEF?", true, "banc") == "xyz");  // #0 : jusqu'à la terminaison
    VERIFIE(instrument_query_block(a, "WF?", true, "banc") == "abc");     // le préfixe « DAT2, » est sauté
    try {
        instrument_query(a, "MUET?", true, "banc");
        return 3;
    } catch (const Error& e) {
        VERIFIE(e.code == -7 && e.origin == "banc");
        VERIFIE(e.message.find("commande « MUET? »") != std::string::npos && e.message.find("délai dépassé") != std::string::npos);
    }
    VERIFIE(instrument_is_open(a));                                      // un délai dépassé ne ferme pas
    VERIFIE(instrument_query(a, "*IDN?", true, "banc") == "SIM");        // la réponse en retard de MUET? a été jetée
    try {
        instrument_query_block(a, "*IDN?", true, "banc");
        return 4;
    } catch (const Error& e) {
        VERIFIE(e.message.find("bloc binaire attendu") != std::string::npos);
    }
    instrument_clear(a, "banc");
    instrument_close(alias);                                             // fermer une copie ferme toutes les copies
    VERIFIE(!instrument_is_open(a));
    instrument_close(a);                                                 // fermer une session fermée ne fait rien
    try {
        instrument_write(a, "X", true, "banc");
        return 5;
    } catch (const Error& e) {
        VERIFIE(e.code == -7 && e.message.find("session fermée") != std::string::npos);
    }
    // Une liaison rompue (l'instrument ferme la connexion) ferme la session, et le rappelle ensuite.
    InstrumentSession b = instrument_open(config, "banc");
    try {
        instrument_query(b, "ADIEU?", true, "banc");
        return 6;
    } catch (const Error& e) {
        VERIFIE(e.message.find("la session est fermée") != std::string::npos);
    }
    VERIFIE(!instrument_is_open(b));
    try {
        instrument_query(b, "*IDN?", true, "banc");
        return 7;
    } catch (const Error& e) {
        VERIFIE(e.message.find("connexion fermée par l'instrument") != std::string::npos);
    }
    // Réglages refusés avant toute ouverture.
    auto bad = config;
    bad.tx = "X";
    try {
        instrument_open(bad, "banc");
        return 8;
    } catch (const Error& e) {
        VERIFIE(e.message.find("terminaison incorrecte") != std::string::npos);
    }
    bad = config;
    bad.type = "serial";
    bad.address = "";
    try {
        instrument_open(bad, "banc");
        return 9;
    } catch (const Error& e) {
        VERIFIE(e.message == "ouverture de l'instrument impossible : port série manquant (COM3, /dev/ttyUSB0…)");
    }
    // Octets en nombres.
    const std::string raw("\x01\x02\xff\xff\x00\x00\x80\x3f", 8);
    VERIFIE(bytes_to_numbers(raw, "u16", false, "banc") == (std::vector<double>{513, 65535, 0, 16256}));
    VERIFIE(bytes_to_numbers(raw, "i16", true, "banc") == (std::vector<double>{258, -1, 0, -32705}));
    VERIFIE(bytes_to_numbers(raw.substr(4), "f32", false, "banc") == (std::vector<double>{1.0}));
    try {
        bytes_to_numbers(raw.substr(1), "i32", false, "banc");
        return 10;
    } catch (const Error& e) {
        VERIFIE(e.code == -4);
    }
    std::puts("ok");
    return 0;
}
"""


def banc_instrument(command):
    if command == b"MULTI?":
        return b"\n\r\nun\ndeux\n"
    if command == b"WMW0":
        return b"\n"
    if command == b"BLOC?":
        return b"#15A\nB\0C\n"
    if command == b"INDEF?":
        return b"#0xyz\n"
    if command == b"WF?":
        return b"DAT2,#13abc\n"
    if command == b"MUET?":
        return [(0.45, b"trop tard\n")]
    if command == b"*IDN?":
        return b"SIM\n"
    if command == b"ADIEU?":
        return FauxInstrument.FERMER
    return None


def compile_banc(tmp_path, source, *extra):
    src = tmp_path / "banc.cpp"
    src.write_text(source, encoding="utf-8")
    exe = tmp_path / "banc"
    flags = ["-std=c++17", "-O1", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror", "-I", RESOURCES]
    r = subprocess.run(["g++", *flags, *extra, str(src), os.path.join(RESOURCES, "instrument_transport.cpp"), "-ldl", "-o", str(exe)],
                       capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stderr
    return exe


def test_runtime_seul(tmp_path):
    """Le runtime des instruments, sans l'outil : lignes vides sautées, lecture suivante, acquittement,
    blocs binaires (# et #0), délai dépassé puis reprise, copies qui partagent la session, liaison rompue,
    réglages refusés, octets en nombres."""
    exe = compile_banc(tmp_path, BANC)
    with FauxInstrument(banc_instrument) as inst:
        r = subprocess.run([str(exe), str(inst.port)], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr


def test_runtime_sous_les_sanitizers(tmp_path):
    """Le même banc, avec AddressSanitizer et UndefinedBehaviorSanitizer : aucun rapport."""
    exe = compile_banc(tmp_path, BANC, "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-g")
    with FauxInstrument(banc_instrument) as inst:
        r = subprocess.run([str(exe), str(inst.port)], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr
        assert "Sanitizer" not in r.stderr, r.stderr
