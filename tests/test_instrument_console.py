"""La console des instruments de l'outil (0.30), par son API : ouvrir une session, échanger, fermer ; un
instrument simulé sur la boucle locale, un pseudo-terminal pour le port série.

    python3 -m pytest tests/test_instrument_console.py
"""
import os
import pty
import select
import sys
import threading
import time
import tty

import pytest

from faux_instrument import FauxInstrument
from harness import Server


def api(srv, action, **data):
    return srv.post("/api/instruments/console/" + action, {"workspace": srv.workspace, **data})


def tcp(port, **kw):
    return {"type": "tcp", "address": "127.0.0.1", "port": port, "timeoutMs": 500, **kw}


def opened(srv, config):
    code, r = api(srv, "open", config=config)
    assert code == 200 and r["ok"] and r["connected"], r
    return r["session"]


def test_echanges_en_tcp():
    """Question (réponse arrivée en deux morceaux), lecture de la ligne suivante, acquittement vide,
    écriture seule, bloc binaire, vider l'entrée ; les octets partis et reçus, en texte et en hexadécimal."""
    def repond(cmd):
        if cmd == b"*IDN?":
            return [(0, b"FAUX,INSTR"), (0.03, b",1\r\nSECOND\r\n")]
        if cmd == b"OUTP OFF":
            return b"\r\n"
        if cmd == b":WAV:DATA?":
            return b"#203\x00\n\xff\r\n"
        return None

    with FauxInstrument(repond, terminator=b"\r\n") as inst, Server() as srv:
        sid = opened(srv, tcp(inst.port, txTerminator="\r\n", rxTerminator="\r\n"))
        code, r = api(srv, "open", config=tcp(inst.port))
        assert code == 400 and "déjà ouverte" in r["error"]
        code, r = api(srv, "exchange", session=sid, mode="query", command="*IDN?")
        assert code == 200 and r["ok"] and r["txComplete"], r
        assert r["tx"]["hex"] == "2A49444E3F0D0A" and r["rx"]["text"] == "FAUX,INSTR,1\\r\\n"
        r = api(srv, "exchange", session=sid, mode="read")[1]
        assert r["rx"]["hex"] == b"SECOND\r\n".hex().upper()
        assert api(srv, "exchange", session=sid, mode="ack", command="OUTP OFF")[1]["rx"]["hex"] == "0D0A"
        r = api(srv, "exchange", session=sid, mode="write", command="CONF:VOLT:DC")[1]
        assert r["ok"] and "rx" not in r and r["tx"]["text"] == "CONF:VOLT:DC\\r\\n", r
        r = api(srv, "exchange", session=sid, mode="block", command=":WAV:DATA?")[1]
        assert r["ok"] and r["rx"]["count"] == 3 and r["rx"]["hex"] == "000AFF", r
        assert api(srv, "exchange", session=sid, mode="clear")[1]["ok"]
        r = api(srv, "close", session=sid)[1]
        assert not r["connected"]
        code, r = api(srv, "exchange", session=sid, mode="read")
        assert code == 400 and "actualisez" in r["error"]
        time.sleep(0.2)
        assert inst.commands == [b"*IDN?", b"OUTP OFF", b"CONF:VOLT:DC", b":WAV:DATA?"]


def test_une_commande_porte_deja_sa_terminaison():
    with FauxInstrument(lambda c: None) as inst, Server() as srv:
        sid = opened(srv, tcp(inst.port))
        code, r = api(srv, "exchange", session=sid, mode="write", command="*CLS\n")
        assert code == 400 and "caractère de contrôle" in r["error"]
        r = api(srv, "exchange", session=sid, mode="write", command="*CLS", appendTerminator=False)[1]
        assert r["tx"]["hex"] == "2A434C53"
        r = api(srv, "exchange", session=sid, mode="write", command="µ OK")[1]
        assert r["ok"] and r["tx"]["text"] == "µ OK\\n"


def test_delai_depasse_et_editeur_disponible():
    """Une question sans réponse : l'éditeur reste servi pendant l'attente, une autre opération de la
    console est refusée, le délai est dit, et la session reste ouverte."""
    arrived = threading.Event()

    def repond(cmd):
        arrived.set()
        return None

    with FauxInstrument(repond) as inst, Server() as srv:
        sid = opened(srv, tcp(inst.port, timeoutMs=900))
        out = []
        t = threading.Thread(target=lambda: out.append(api(srv, "exchange", session=sid, mode="query", command="RIEN?")))
        t.start()
        assert arrived.wait(3)
        start = time.monotonic()
        assert srv.get("/api/state")[0] == 200
        assert time.monotonic() - start < 0.6
        code, r = api(srv, "status")
        assert code == 409 and "déjà en cours" in r["error"]
        code, r = srv.post("/api/workspace/open", {"path": os.path.join(srv.tmp, "autre"), "create": True})
        assert code == 409
        t.join(5)
        code, r = out[0]
        assert code == 200 and not r["ok"] and r["connected"] and r["txComplete"], r
        assert r["error"].startswith("délai dépassé (900 ms sans réponse) ; la session reste ouverte")
        assert api(srv, "status")[1]["connected"]


def test_instrument_qui_ferme_la_connexion():
    with FauxInstrument(lambda c: FauxInstrument.FERMER) as inst, Server() as srv:
        sid = opened(srv, tcp(inst.port))
        code, r = api(srv, "exchange", session=sid, mode="query", command="ADIEU?")
        assert code == 200 and not r["ok"] and not r["connected"], r
        assert r["error"] == "connexion fermée par l'instrument : la session est fermée"


def test_jeton_requetes_incorrectes_et_workspace():
    with FauxInstrument(lambda c: None) as inst, Server() as srv:
        assert srv.request("POST", "/api/instruments/console/status", {"workspace": srv.workspace}, token=False)[0] == 403
        assert srv.post("/api/instruments/console/status", {"workspace": "ailleurs"})[0] == 409
        for config, why in [(tcp(inst.port, rxTerminator=""), "il faut une terminaison des réponses"),
                            (tcp(inst.port, txTerminator="X"), "terminaison incorrecte"),
                            (dict(type="tcp", address="127.0.0.1", port=0), "port TCP hors limites"),
                            (dict(type="usb", address="x"), "transport inconnu"),
                            (dict(type="serial", address=""), "port série manquant")]:
            code, r = api(srv, "open", config=config)
            assert code == 200 and not r["ok"] and why in r["error"], (config, r)
        assert api(srv, "open", config={"type": "tcp", "address": "127.0.0.1", "port": "5025"})[0] == 400
        assert api(srv, "open", config="tcp")[0] == 400
        assert api(srv, "frobnicate")[0] == 400
        sid = opened(srv, dict(type="tcp", address="localhost", port=inst.port, timeoutMs=500))   # un nom, pas seulement une IP
        assert api(srv, "exchange", session="autre", mode="write", command="*IDN?")[0] == 400
        assert api(srv, "exchange", session=sid, mode="frobnicate", command="*IDN?")[0] == 400
        assert api(srv, "exchange", session=sid, mode="query", command="")[0] == 400
        # Changer de workspace ferme la session.
        new = os.path.join(srv.tmp, "neuf")
        assert srv.post("/api/workspace/open", {"path": new, "create": True})[0] == 200
        assert api(srv, "status")[0] == 409
        assert not srv.post("/api/instruments/console/status", {"workspace": new})[1]["connected"]


def test_recherche_des_ports_et_de_visa():
    with Server() as srv:
        code, r = api(srv, "discover", type="serial")
        assert code == 200 and r["ok"] and isinstance(r["resources"], list)
        code, r = api(srv, "discover", type="visa")   # VISA n'est pas installé ici
        assert code == 200 and not r["ok"] and r["error"].startswith("VISA introuvable"), r
        assert api(srv, "discover", type="tcp")[0] == 400


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="pseudo-terminaux de Linux")
def test_port_serie_par_un_pseudo_terminal():
    """Un FY6900 simulé sur un pseudo-terminal : la question saute la ligne vide d'un acquittement
    précédent (lignes vides sautées), l'acquittement se lit même vide."""
    master, slave = pty.openpty()
    tty.setraw(master)
    try:
        with Server() as srv:
            sid = opened(srv, dict(type="serial", address=os.ttyname(slave), baudRate=115200, stopBits=2, timeoutMs=1500, skipEmpty=True))

            def receive(expected):
                data = b""
                deadline = time.time() + 5
                while not data.endswith(b"\n") and time.time() < deadline:
                    if select.select([master], [], [], 0.1)[0]:
                        data += os.read(master, 100)
                assert data == expected

            out = []
            t = threading.Thread(target=lambda: out.append(api(srv, "exchange", session=sid, mode="ack", command="WMW01")))
            t.start()
            receive(b"WMW01\n")
            os.write(master, b"\n")
            t.join(5)
            assert out[0][1]["ok"] and out[0][1]["rx"]["hex"] == "0A", out
            t = threading.Thread(target=lambda: out.append(api(srv, "exchange", session=sid, mode="query", command="UMO")))
            t.start()
            receive(b"UMO\n")
            os.write(master, b"\nFY6900\n")
            t.join(5)
            assert out[1][1]["rx"]["text"] == "FY6900\\n", out
            assert api(srv, "close", session=sid)[1]["ok"]
    finally:
        os.close(master)
        os.close(slave)
