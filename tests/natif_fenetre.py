"""Déboguer dans la vraie fenêtre de Filaire (Edge en mode application), au vrai clavier et à la vraie souris, sur un vrai Windows.

    python -X utf8 tests/natif_fenetre.py [--dossier <essais>] [--calme <secondes>] [--patience <secondes>] [--quoi editeur|bureau]

À côté de tests/natif.py, dont il prend l'outil, le compilateur et l'isolement. Il attend que personne ne se serve du poste (ni clavier
ni souris depuis « calme » secondes, session ouverte, rien en plein écran), ouvre la fenêtre, y joue ses gestes, la ferme. Si quelqu'un
touche au clavier ou à la souris, il s'arrête et ferme tout. Ses images : la fenêtre seule, jamais l'écran.

Ce qu'un navigateur piloté ne dit pas : F11 entre dans un bloc et ne passe pas en plein écran, F5 ne recharge pas la page, F9 et F10
restent à l'éditeur, la bulle vient sous une souris qui bouge pour de bon.
"""
import ctypes
import json
import os
import struct
import subprocess
import sys
import time
import traceback
import zlib
from ctypes import wintypes

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, ICI)

u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
g32 = ctypes.WinDLL("gdi32", use_last_error=True)
ntdll = ctypes.WinDLL("ntdll")
k32.OpenProcess.restype = ctypes.c_void_p
u32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
u32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))                  # les pixels de l'écran, tels quels
for f in ("GetForegroundWindow", "FindWindowExW", "GetDC", "OpenInputDesktop", "MonitorFromWindow", "WindowFromPoint", "GetAncestor"):
    getattr(u32, f).restype = ctypes.c_void_p
for f in ("CreateCompatibleDC", "CreateCompatibleBitmap", "SelectObject"):
    getattr(g32, f).restype = ctypes.c_void_p
u32.FindWindowExW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p]
P = ctypes.c_void_p

F5, F8, F9, F10, F11, MAJ = 0x74, 0x77, 0x78, 0x79, 0x7A, 0x10


class Revenu(Exception):
    """Quelqu'un se sert du poste."""


class Souris(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("data", wintypes.DWORD), ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]


class Clavier(ctypes.Structure):
    _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]


class Quoi(ctypes.Union):
    _fields_ = [("mi", Souris), ("ki", Clavier)]


class Entree(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", Quoi)]


class DernierGeste(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def dernier_geste():
    d = DernierGeste(ctypes.sizeof(DernierGeste), 0)
    u32.GetLastInputInfo(ctypes.byref(d))
    return d.dwTime


def calme():
    """Depuis combien de secondes personne n'a touché au clavier ni à la souris."""
    return ((k32.GetTickCount() - dernier_geste()) & 0xFFFFFFFF) / 1000


def rectangle(h):
    r = wintypes.RECT()
    u32.GetWindowRect(P(h), ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def classe(h):
    b = ctypes.create_unicode_buffer(256)
    u32.GetClassNameW(P(h), b, 256)
    return b.value


def ligne_de_commande(pid):
    """Comment un programme a été lancé ; vide : on n'a pas le droit de le lire."""
    h = k32.OpenProcess(0x1000, False, pid)                             # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        n = wintypes.ULONG()
        ntdll.NtQueryInformationProcess(P(h), 60, None, 0, ctypes.byref(n))      # ProcessCommandLineInformation
        b = ctypes.create_string_buffer(n.value + 16)
        if ntdll.NtQueryInformationProcess(P(h), 60, b, n.value, ctypes.byref(n)):
            return ""
        return ctypes.wstring_at(struct.unpack_from("P", b, 8)[0], struct.unpack_from("H", b)[0] // 2)
    finally:
        k32.CloseHandle(P(h))


def fenetres(dossier, sorte="Chrome_WidgetWin_1"):
    """Les fenêtres visibles d'une classe (d'office, celles d'un navigateur Chromium, Edge compris) que cet essai a ouvertes : la
    ligne de commande de leur programme nomme son dossier. Jamais une fenêtre de l'utilisateur, même ouverte entre-temps."""
    trouve, siens = [], {}

    @ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p)
    def une(h, _):
        if u32.IsWindowVisible(P(h)) and classe(h) == sorte:
            pid = wintypes.DWORD()
            u32.GetWindowThreadProcessId(P(h), ctypes.byref(pid))
            if pid.value not in siens:
                siens[pid.value] = dossier.lower() in ligne_de_commande(pid.value).lower()
            if siens[pid.value]:
                trouve.append(h)
        return True
    u32.EnumWindows(une, None)
    return trouve


def occupe():
    """Pourquoi la fenêtre ne peut pas s'ouvrir maintenant ; None : elle le peut."""
    bureau = u32.OpenInputDesktop(0, False, 1)
    if not bureau:
        return "la session est verrouillée"
    u32.CloseDesktop(P(bureau))
    h = u32.GetForegroundWindow()
    if h and classe(h) not in ("Progman", "WorkerW", "Shell_TrayWnd", "#32769"):         # le bureau ; de Wine, le dernier
        infos = (wintypes.DWORD * 10)()
        infos[0] = 40
        u32.GetMonitorInfoW(P(u32.MonitorFromWindow(P(h), 2)), infos)
        ecran = struct.unpack("4i", bytes(infos)[4:20])
        if rectangle(h) == ecran:
            return "une application occupe tout un écran"
    return None


# --- les gestes -------------------------------------------------------------------------------------------------------------------

class Gestes:
    def __init__(self, fenetre):
        self.fenetre = fenetre
        self.dernier = dernier_geste()
        self.souris = None

    def surveille(self):
        """Seuls nos gestes sont arrivés depuis le dernier."""
        p = wintypes.POINT()
        u32.GetCursorPos(ctypes.byref(p))
        if ((dernier_geste() - self.dernier) & 0xFFFFFFFF) > 60 or (self.souris and (p.x, p.y) != self.souris):
            raise Revenu()

    def envoie(self, *entrees):
        for e in entrees:
            assert u32.SendInput(1, ctypes.byref(e), ctypes.sizeof(Entree)) == 1, ctypes.get_last_error()
            time.sleep(0.03)
        self.dernier = dernier_geste()

    def devant(self):
        """La fenêtre passe devant : un geste vide donne le droit de l'y mettre."""
        for _ in range(8):
            if u32.GetForegroundWindow() == self.fenetre:
                return
            self.envoie(Entree(0, Quoi(mi=Souris(0, 0, 0, 0, 0, 0))))
            u32.SetForegroundWindow(P(self.fenetre))
            time.sleep(0.25)
        raise AssertionError(f"la fenêtre ne passe pas devant ({classe(u32.GetForegroundWindow() or 0)} y est)")

    def frappe(self, vk, maj=False):
        self.surveille()
        self.devant()
        touches = ([(MAJ, 0)] if maj else []) + [(vk, 0), (vk, 2)] + ([(MAJ, 2)] if maj else [])
        self.envoie(*(Entree(1, Quoi(ki=Clavier(k, u32.MapVirtualKeyW(k, 0), sens, 0, 0))) for k, sens in touches))

    def va(self, page, x, y):
        """La souris sur un point de la page, donné en pixels de la page ; en plusieurs pas, comme une main."""
        self.surveille()
        self.devant()
        rendu = u32.FindWindowExW(P(self.fenetre), None, "Chrome_RenderWidgetHostHWND", None)
        gauche, haut, _, _ = rectangle(rendu or self.fenetre)
        ratio = page.evaluate("devicePixelRatio")
        fin = round(gauche + x * ratio), round(haut + y * ratio)
        p = wintypes.POINT()
        u32.GetCursorPos(ctypes.byref(p))
        for k in range(1, 9):
            self.souris = p.x + (fin[0] - p.x) * k // 8, p.y + (fin[1] - p.y) * k // 8
            u32.SetCursorPos(*self.souris)
            time.sleep(0.02)
        self.dernier = dernier_geste()

    def clique(self, page, x, y, droit=False):
        self.va(page, x, y)
        dessous = u32.GetAncestor(P(u32.WindowFromPoint(wintypes.POINT(*self.souris))), 2)       # GA_ROOT
        assert dessous == self.fenetre, f"une autre fenêtre couvre celle de l'essai ({classe(dessous or 0)})"
        bas, haut = (8, 16) if droit else (2, 4)
        self.envoie(Entree(0, Quoi(mi=Souris(0, 0, 0, bas, 0, 0))), Entree(0, Quoi(mi=Souris(0, 0, 0, haut, 0, 0))))


def photo(h, chemin):
    """La fenêtre seule, telle qu'elle est dessinée, dans un PNG."""
    x0, y0, x1, y1 = rectangle(h)
    w, n = x1 - x0, y1 - y0
    ecran = u32.GetDC(None)
    dc = g32.CreateCompatibleDC(P(ecran))
    bmp = g32.CreateCompatibleBitmap(P(ecran), w, n)
    ancien = g32.SelectObject(P(dc), P(bmp))
    u32.PrintWindow(P(h), P(dc), 2)
    entete = struct.pack("<IiiHHIIiiII", 40, w, -n, 1, 32, 0, 0, 0, 0, 0, 0)
    pixels = ctypes.create_string_buffer(w * n * 4)
    g32.GetDIBits(P(dc), P(bmp), 0, n, pixels, ctypes.create_string_buffer(entete, 44), 0)
    g32.SelectObject(P(dc), P(ancien))
    g32.DeleteObject(P(bmp))
    g32.DeleteDC(P(dc))
    u32.ReleaseDC(None, P(ecran))
    brut, rvb = pixels.raw, bytearray(w * n * 3)
    rvb[0::3], rvb[1::3], rvb[2::3] = brut[2::4], brut[1::4], brut[0::4]
    lignes = b"".join(b"\0" + bytes(rvb[k * w * 3:(k + 1) * w * 3]) for k in range(n))

    def bloc(nom, corps):
        return struct.pack(">I", len(corps)) + nom + corps + struct.pack(">I", zlib.crc32(nom + corps))
    with open(chemin, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", w, n, 8, 2, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(lignes, 6)) + bloc(b"IEND", b""))


# --- l'essai ---------------------------------------------------------------------------------------------------------------------

def essai(dossier, dit):
    from harness import Server, free_port
    from playwright.sync_api import expect, sync_playwright
    from test_debogage import banc, sans_fin
    from test_ui_debogage import LIBELLE, ici, ouvre, sur_le_bloc, sur_le_fil

    class EnFenetre(Server):
        """L'outil, sa fenêtre ouverte par lui : --app à la place de --no-browser."""

        def start(self):
            vrai = subprocess.Popen

            def lance(cmd, **options):
                options["env"].update(FILAIRE_APP_PROFILE=os.path.join(dossier, "profil"), FILAIRE_APP_FLAGS=f"--remote-debugging-port={cdp}")
                return vrai(["--app" if a == "--no-browser" else a for a in cmd], **options)
            subprocess.Popen = lance
            try:
                return super().start()
            finally:
                subprocess.Popen = vrai

    cdp = free_port()
    srv = EnFenetre(workspace=os.path.join(dossier, "ws"))
    debut = time.time()
    try:
        srv.start()
        h = None
        while not h and time.time() < debut + 60:
            h = next(iter(fenetres(dossier)), None)
            time.sleep(0.1)
        assert h, "la fenêtre ne s'ouvre pas"
        dit("la fenêtre s'ouvre", round(time.time() - debut, 1), "s")
        with sync_playwright() as pw:
            nav, limite = None, time.time() + 30
            while nav is None:
                try:
                    nav = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp}")
                except Exception:
                    if time.time() > limite:
                        raise
                    time.sleep(0.5)
            page = next(p for c in nav.contexts for p in c.pages if p.url.startswith(srv.url))
            page.set_default_timeout(20000)
            erreurs = []
            page.on("console", lambda m: erreurs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: erreurs.append(str(e)))
            joue(page, srv, Gestes(h), h, dossier, dit, dict(expect=expect, banc=banc, sans_fin=sans_fin, LIBELLE=LIBELLE, ici=ici, ouvre=ouvre, sur_le_bloc=sur_le_bloc, sur_le_fil=sur_le_fil))
            dit("console du navigateur :", erreurs or "aucune erreur")
        u32.PostMessageW(P(h), 0x0010, None, None)                      # la croix de la fenêtre
        code = srv.proc.wait(timeout=20)
        dit("fenêtre fermée : l'outil finit de lui-même, code", code)
    finally:
        if srv.proc and srv.proc.poll() is None:
            srv.proc.kill()
        for f in fenetres(dossier):
            u32.PostMessageW(P(f), 0x0010, None, None)


def joue(page, srv, main, h, dossier, dit, outils):
    expect, ici, LIBELLE, sur_le_bloc, sur_le_fil = (outils[k] for k in ("expect", "ici", "LIBELLE", "sur_le_bloc", "sur_le_fil"))
    rates = []

    def etat():
        return page.evaluate("""() => ({ dit: document.querySelector('#run-label').textContent, ou: [...document.querySelectorAll('.dbg-at.now')].map((g) => g.dataset.node),
            vi: document.querySelector('.tab.active .tab-name')?.textContent, plein: matchMedia('(display-mode: fullscreen)').matches, temoin: window.temoin === 1, taille: [innerWidth, innerHeight, devicePixelRatio] })""")

    def verifie(quoi, vrai, **plus):
        dit("bon " if vrai else "RATÉ", quoi, json.dumps(plus, ensure_ascii=False) if plus else "")
        if not vrai:
            rates.append(quoi)

    def arrete(vk, maj=False, delai=60000):
        avant = page.evaluate("window.lieux")
        t = time.time()
        main.frappe(vk, maj)
        page.wait_for_function("(avant) => window.lieux > avant", arg=avant, timeout=delai)
        expect(page.locator(LIBELLE)).to_have_text("En pause")
        return round((time.time() - t) * 1000)

    outils["ouvre"](srv, page, outils["banc"])
    page.evaluate("window.temoin = 1")                                  # une page rechargée l'aurait perdu
    main.devant()
    cadre, depart = rectangle(h), etat()
    dit("fenêtre", cadre, "page", depart["taille"])

    def intacte(quoi):
        e = etat()
        verifie(f"{quoi} : ni plein écran, ni page rechargée, ni fenêtre changée", not e["plein"] and e["temoin"] and rectangle(h) == cadre and e["taille"] == depart["taille"], fenetre=rectangle(h), taille=e["taille"])

    main.clique(page, *sur_le_bloc(page, "n4"))
    expect(page.locator('.node.selected[data-id="n4"]')).to_have_count(1)
    main.frappe(F9)
    expect(page.locator(".dbg-break.on-node")).to_have_count(1)
    verifie("F9 pose un point d'arrêt et coche « Débogage »", page.locator("#chk-debug").is_checked())
    page.wait_for_timeout(500)
    intacte("F9")
    ms = arrete(F5, delai=180000)
    verifie("F5 compile, lance et s'arrête au point d'arrêt", ici(page) == [["now", "n4"]], ms=ms)
    intacte("F5")
    photo(h, os.path.join(dossier, "1-arret.png"))
    pas = [arrete(F11) for _ in range(2)]                               # l'affichage, puis l'appel du tour suivant
    verifie("F11 avance quand il n'y a rien où entrer", etat()["ou"] == ["n3"], ms=pas, ou=etat()["ou"])
    ms = arrete(F11)
    e = etat()
    verifie("F11 entre dans le sous-VI", (e["vi"], e["ou"]) == ("Doubler", ["n2"]), ms=ms, vi=e["vi"], ou=e["ou"])
    page.wait_for_timeout(700)
    intacte("F11")
    photo(h, os.path.join(dossier, "2-sous-vi.png"))
    ms = arrete(F10)
    verifie("F10 passe au bloc suivant", etat()["ou"] == ["n4"], ms=ms)
    intacte("F10")
    ms = arrete(F11, maj=True)
    e = etat()
    verifie("Maj+F11 sort du sous-VI", (e["vi"], e["ou"]) == ("Main", ["n4"]), ms=ms, vi=e["vi"], ou=e["ou"])
    intacte("Maj+F11")
    # La vraie souris sur un fil : sa valeur ; son menu : une sonde.
    main.va(page, 3, 3)
    main.va(page, *sur_le_fil(page, "w14"))
    bulle = page.locator(".dbg-tip")
    expect(bulle).to_be_visible()
    expect(bulle.locator(".dbg-value")).to_have_text("2")
    verifie("la valeur d'un fil sous la souris", True, bulle=bulle.inner_text().split("\n"))
    photo(h, os.path.join(dossier, "3-bulle.png"))
    main.clique(page, *sur_le_fil(page, "w13"), droit=True)
    entree = page.locator(".menu-item", has_text="Poser une sonde")
    expect(entree).to_be_visible()
    r = entree.bounding_box()
    main.clique(page, r["x"] + r["width"] / 2, r["y"] + r["height"] / 2)
    expect(page.locator('.dbg-probe[data-wire="n4.out"]')).to_have_count(1)
    ms = arrete(F8)
    verifie("la sonde suit son fil ; F8 continue jusqu'au tour suivant", page.locator('.dbg-probe[data-wire="n4.out"] .dbg-val').text_content() == "2" and etat()["ou"] == ["n4"], ms=ms)
    photo(h, os.path.join(dossier, "4-sonde.png"))
    main.frappe(F5)
    expect(page.locator(LIBELLE)).to_have_text("Exécuter", timeout=30000)
    verifie("F5 continue jusqu'au bout ; la sonde garde la dernière valeur", page.locator('.dbg-probe[data-wire="n4.out"] .dbg-val').text_content() == "6")
    intacte("F5 (continuer)")
    # Un programme qui ne finit pas : F8 l'arrête où il est ; « Arrêter » le finit.
    outils["ouvre"](srv, page, outils["sans_fin"])
    page.evaluate("window.temoin = 1")
    page.locator("#chk-debug").check()
    main.frappe(F5)
    expect(page.locator(LIBELLE)).to_have_text("Exécution…", timeout=180000)
    t = time.time()
    expect(page.locator("#dbg-pause")).to_be_enabled(timeout=120000)    # un antivirus peut retenir le programme bien après « Exécution… »
    dit("« Exécution… », puis le programme répond en", round(time.time() - t, 1), "s")
    page.wait_for_timeout(1500)
    ms = arrete(F8)
    verifie("F8 met en pause un programme qui tourne", len(etat()["ou"]) == 1, ms=ms, ou=ici(page))
    photo(h, os.path.join(dossier, "5-pause.png"))
    r = page.locator("#btn-stop").bounding_box()
    main.clique(page, r["x"] + r["width"] / 2, r["y"] + r["height"] / 2)
    expect(page.locator(LIBELLE)).to_have_text("Exécuter", timeout=30000)
    verifie("« Arrêter » le finit", page.locator(".dbg-at").count() == 0)
    intacte("à la fin")
    dit("total :", "tout est bon" if not rates else f"{len(rates)} ratés : {rates}")


def essai_bureau(dossier, dit):
    """Un programme à fenêtre de bureau (DemoTableauDeBord, « window.kind » mis à « desktop »), arrêté à un point d'arrêt : Windows
    ne doit pas dire sa fenêtre « ne répond pas » ; il repart, s'arrête encore, et sa fenêtre fermée à ce moment-là le finit."""
    from harness import Server, ecrit
    from test_debogage import Debogueur
    with Server(workspace=os.path.join(dossier, "ws")) as srv:
        f = os.path.join(srv.workspace, "DemoTableauDeBord", "ihm", "principale", "vue.ihm.json")
        with open(f, encoding="utf-8") as lu:
            vue = json.load(lu)
        vue["window"]["kind"] = "desktop"
        ecrit(f, vue)
        dbg, debut = Debogueur(srv, "DemoTableauDeBord"), time.time()
        dbg.lance()
        dbg.attend("running", 400)
        h = None
        while not h and time.time() < debut + 420:
            h = next(iter(fenetres(dossier, "SDL_app")), None)
            time.sleep(0.05)
        assert h, "la fenêtre du programme ne s'ouvre pas"
        dit("le programme compilé, sa fenêtre ouverte en", round(time.time() - debut, 1), "s ;", rectangle(h))
        u32.SendMessageTimeoutW.argtypes = [P, wintypes.UINT, P, P, wintypes.UINT, wintypes.UINT, P]

        def repond(secondes):
            """Interrogée quatre fois par seconde : combien de fois Windows la dit figée, et sa réponse la plus lente, en ms."""
            figee, lente, fin = 0, 0, time.time() + secondes
            while time.time() < fin:
                t = time.time()
                figee += bool(u32.IsHungAppWindow(P(h))) or not u32.SendMessageTimeoutW(P(h), 0, None, None, 2, 2000, ctypes.byref(ctypes.c_size_t()))
                lente = max(lente, (time.time() - t) * 1000)
                time.sleep(0.25)
            return figee, round(lente)
        dit("en marche : figée, réponse la plus lente (ms)", repond(2))
        dbg.reperes([{"vi": "Main", "node": "b8"}])
        assert dbg.ou() == [("Main", "b8")]
        figee, lente = repond(8)
        dit("bon " if not figee else "RATÉ", "arrêtée huit secondes, la fenêtre répond toujours : figée, réponse la plus lente (ms)", (figee, lente))
        photo(h, os.path.join(dossier, "bureau-arretee.png"))
        n = dbg.valeur("Main", "b6.out")["n"]
        assert dbg.fais("continue")["ok"] and dbg.ou() == [("Main", "b8")] and dbg.valeur("Main", "b6.out")["n"] == n + 1
        dbg.reperes()
        assert dbg.fais("continue")["ok"]
        dbg.attend("running")
        dit("repart, figée :", repond(2))
        photo(h, os.path.join(dossier, "bureau-repart.png"))
        dbg.reperes([{"vi": "Main", "node": "b8"}])
        assert dbg.ou() == [("Main", "b8")]
        u32.PostMessageW(P(h), 0x0010, None, None)
        fin = dbg.attend("done", 30)
        dit("bon " if "vis" in fin else "RATÉ", "fermée pendant l'arrêt : le programme finit, ses dernières valeurs restent ; code", srv.wait_job()[0].get("exitCode"))


def principal(args):
    from natif import edge
    options = {"--dossier": os.path.join(os.path.dirname(RACINE), "essais"), "--calme": "20", "--patience": "1800", "--quoi": "editeur"}
    while args and args[0] in options:
        options[args[0]] = args[1]
        args = args[2:]
    dossier = os.path.join(os.path.abspath(options["--dossier"]), time.strftime("fenetre-%H%M%S"))
    os.makedirs(os.path.join(dossier, "tmp"))
    os.environ.setdefault("FILAIRE", os.path.join(RACINE, "filaire-console.exe"))
    os.environ.setdefault("FILAIRE_DEV", "0")
    os.environ.update(TEMP=os.path.join(dossier, "tmp"), TMP=os.path.join(dossier, "tmp"), LOCALAPPDATA=os.path.join(dossier, "local"), APPDATA=os.path.join(dossier, "roaming"),
                      FILAIRE_CACHE_TIERS=os.path.join(os.path.abspath(options["--dossier"]), "tiers"),
                      FILAIRE_APP_BROWSER=os.environ.get("FILAIRE_CHROMIUM") or edge())
    journal = open(os.path.join(dossier, "rapport.txt"), "w", encoding="utf-8")

    def dit(*quoi):
        ligne = time.strftime("%H:%M:%S  ") + " ".join(map(str, quoi))
        print(ligne, flush=True)
        journal.write(ligne + "\n")
        journal.flush()

    limite = time.time() + float(options["--patience"])
    while calme() < float(options["--calme"]) or occupe():
        if time.time() > limite:
            dit("jamais libre :", occupe() or "quelqu'un s'en sert")
            return 3
        time.sleep(1)
    try:
        {"editeur": essai, "bureau": essai_bureau}[options["--quoi"]](dossier, dit)
        return 0
    except Revenu:
        dit("arrêté : quelqu'un se sert du poste")
        return 2
    except Exception:
        dit("RATÉ\n" + traceback.format_exc()[-3000:])
        return 1


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
