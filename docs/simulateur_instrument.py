"""Un instrument simulé, pour essayer Filaire sans matériel : un multimètre SCPI sur la boucle locale (TCP),
ou derrière un port série virtuel (Linux et macOS, --serie).

    python docs/simulateur_instrument.py              127.0.0.1:5025, comme un instrument en réseau
    python docs/simulateur_instrument.py --port 5026
    python3 docs/simulateur_instrument.py --serie     un pseudo-terminal, dont le nom s'affiche

Il répond à :
    *IDN?                 FILAIRE,SIMULATEUR,0001,0.30
    *RST, *CLS            remet à zéro, vide la file des erreurs
    CONF:VOLT:DC [calibre], CONF:CURR:DC      (rien à répondre)
    MEAS:VOLT:DC?         une tension d'environ 3,3 V, un peu bruitée
    MEAS:CURR:DC?         un courant d'environ 0,12 A
    :WAV:DATA?            une période de sinusoïde, 1000 points, en bloc binaire IEEE 488.2 (octets non signés)
    SYST:ERR?             la première erreur de la file, ou 0,"No error"
Une question qu'il ne connaît pas met -113,"Undefined header" dans la file, sans réponse, comme le fait un
vrai instrument : le bloc qui l'a posée dépasse son délai.

Python 3, sans rien à installer. Ctrl+C l'arrête.
"""
import argparse
import math
import os
import random
import socketserver
import sys
import threading

errors = []
lock = threading.Lock()


def answer(command):
    """La réponse à une commande (des octets, terminaison comprise), ou None."""
    c = command.strip().upper()
    with lock:
        if c == "*IDN?":
            return b"FILAIRE,SIMULATEUR,0001,0.30\n"
        if c in ("*RST", "*CLS"):
            errors.clear()
            return None
        if c.startswith("CONF:VOLT:DC") or c.startswith("CONF:CURR:DC"):
            return None
        if c == "MEAS:VOLT:DC?":
            return f"{3.3 + random.gauss(0, 0.002):+.6E}\n".encode("ascii")
        if c == "MEAS:CURR:DC?":
            return f"{0.12 + random.gauss(0, 0.0005):+.6E}\n".encode("ascii")
        if c == ":WAV:DATA?":
            data = bytes(round(127.5 + 127 * math.sin(2 * math.pi * i / 1000)) for i in range(1000))
            return b"#41000" + data + b"\n"
        if c == "SYST:ERR?":
            return (errors.pop(0) if errors else '0,"No error"').encode("ascii") + b"\n"
        if c.endswith("?"):
            errors.append('-113,"Undefined header"')
        return None


def serve_lines(read, write, show):
    """Lit des commandes terminées par LF (un CR devant est toléré) et répond."""
    pending = b""
    while True:
        data = read()
        if not data:
            return
        pending += data
        while b"\n" in pending:
            line, pending = pending.split(b"\n", 1)
            command = line.rstrip(b"\r").decode("ascii", "replace")
            reply = answer(command)
            show(f"← {command}" + (f"   → {reply[:60]!r}" if reply else ""))
            if reply:
                write(reply)


class Client(socketserver.BaseRequestHandler):
    def handle(self):
        print(f"connexion de {self.client_address[0]}:{self.client_address[1]}", flush=True)
        serve_lines(lambda: self.request.recv(65536), self.request.sendall, lambda t: print(t, flush=True))
        print("connexion fermée", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Un multimètre SCPI simulé, pour essayer Filaire sans matériel.")
    parser.add_argument("--port", type=int, default=5025, help="port TCP (5025 par défaut)")
    parser.add_argument("--serie", action="store_true", help="un port série virtuel (pseudo-terminal) au lieu du TCP")
    args = parser.parse_args()
    if args.serie:
        if os.name == "nt":
            sys.exit("--serie : pas de pseudo-terminal sous Windows ; un couple de ports virtuels (com0com) fait l'affaire.")
        import pty
        import tty
        master, slave = pty.openpty()
        tty.setraw(master)
        print(f"Port série virtuel : {os.ttyname(slave)}  (Ctrl+C pour arrêter)", flush=True)
        try:
            serve_lines(lambda: os.read(master, 65536), lambda b: os.write(master, b), lambda t: print(t, flush=True))
        except (KeyboardInterrupt, OSError):
            pass
        return
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", args.port), Client) as server:
        print(f"Simulateur à l'écoute sur 127.0.0.1:{args.port}  (Ctrl+C pour arrêter)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
