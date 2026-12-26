"""Un instrument simulé, pour les essais des instruments (0.30) : un serveur TCP sur la boucle locale qui
lit des commandes terminées et répond ce que dit sa fonction de réponse.

    with FauxInstrument(lambda cmd: b"SIM\\n" if cmd == b"*IDN?" else None) as inst:
        ... se connecter à 127.0.0.1:inst.port ...
    assert inst.commands == [b"*IDN?"]

respond(commande) reçoit la commande sans sa terminaison et rend les octets à renvoyer, ou None pour
ne rien répondre. Elle peut aussi rendre une liste de (délai en s, octets) : des envois espacés ; ou
FauxInstrument.FERMER, pour fermer la connexion comme un instrument qu'on éteint. Les connexions sont
servies l'une après l'autre ; closed compte celles que le client a fermées."""
import socket
import threading
import time


class FauxInstrument:
    FERMER = object()

    def __init__(self, respond, terminator=b"\n"):
        self.respond = respond
        self.terminator = terminator
        self.commands = []
        self.errors = []
        self.closed = 0
        self.connections = 0
        self._listener = socket.socket()
        self._listener.bind(("127.0.0.1", 0))
        self._listener.listen(4)
        self._listener.settimeout(0.2)
        self.port = self._listener.getsockname()[1]
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stop()

    def stop(self):
        self._stop.set()
        self._thread.join(5)
        self._listener.close()
        assert not self.errors, self.errors

    def _serve(self):
        while not self._stop.is_set():
            try:
                conn, _ = self._listener.accept()
            except OSError:
                continue
            self.connections += 1
            try:
                self._talk(conn)
            except Exception as e:   # noqa: BLE001 — rapporté par stop()
                self.errors.append(e)
            finally:
                conn.close()

    def _talk(self, conn):
        conn.settimeout(0.2)
        pending = b""
        while not self._stop.is_set():
            try:
                data = conn.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                return
            if not data:
                self.closed += 1
                return
            pending += data
            while self.terminator in pending:
                command, pending = pending.split(self.terminator, 1)
                self.commands.append(command)
                answer = self.respond(command)
                if answer is None:
                    continue
                if answer is FauxInstrument.FERMER:
                    return
                if isinstance(answer, (bytes, bytearray)):
                    answer = [(0, answer)]
                for delay, chunk in answer:
                    if delay:
                        time.sleep(delay)
                    conn.sendall(chunk)
