"""Le Wi-Fi des programmes (0.53), au plus près : resources/wifi_calc.cpp et resources/wifi_transport.cpp.

Il n'y a pas de carte Wi-Fi ici, et le noyau n'a pas nl80211. Les calculs du RSSI se comparent à numpy et à scipy ; les
éléments d'information des trames, à ce que la norme 802.11 en dit ; nl80211 se joue par un faux noyau
(tests/faux_nl80211.cpp, mis en tête par LD_PRELOAD, ou lié au banc) qui répond aux sockets netlink comme le noyau, et
tient un journal ; Native Wifi, la branche Windows, par un faux wlanapi.dll (tests/banc_wifi_windows.cpp) qui surveille
la discipline de qui l'appelle. Retirer une précaution du transport fait échouer ces faux. Ce qui se lit (les trames, les
datagrammes, les listes de Windows) se passe au hasard sous ASan et UBSan.

    python3 -m pytest tests/test_wifi_transport.py
"""
import math
import os
import shutil
import subprocess

import pytest

from harness import ROOT

np = pytest.importorskip("numpy")
optimize = pytest.importorskip("scipy.optimize")

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
WINSTUB = os.path.join(HERE, "winstub")
CALC = os.path.join(RESOURCES, "wifi_calc.cpp")
TRANSPORT = os.path.join(RESOURCES, "wifi_transport.cpp")
FAUX = os.path.join(HERE, "faux_nl80211.cpp")
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]
ASAN = ["-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined"]


def compile_(d, name, sources, *flags, includes=(RESOURCES,), compiler="g++"):
    exe = os.path.join(str(d), name)
    inc = [x for i in includes for x in ("-I", i)]
    r = subprocess.run([compiler, "-std=c++17", *flags, *inc, "-o", exe, *sources, "-pthread", "-ldl"], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_wifi"), "banc_wifi", [os.path.join(HERE, "banc_wifi.cpp"), CALC, TRANSPORT], "-O1", *WARNINGS)


@pytest.fixture(scope="module")
def faux(tmp_path_factory):
    d = tmp_path_factory.mktemp("faux_nl80211")
    lib = d / "libfaux_nl80211.so"
    r = subprocess.run(["g++", "-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror", "-shared", "-fPIC", "-o", str(lib), FAUX, "-ldl", "-pthread"],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr
    return str(lib)


def h(texte):
    return texte.encode("utf-8").hex() if texte else "-"


def deh(x):
    return "" if x == "-" else bytes.fromhex(x).decode("utf-8")


def nombres(texte):
    return [] if texte == "-" else [float(v) for v in texte.split(",")]


def liste(valeurs):
    return ",".join(repr(float(v)) for v in valeurs) if len(valeurs) else "-"


def demande(exe, lignes, env=None, timeout=120):
    """Les commandes, une par ligne ; les réponses, sans leur « ok » (une erreur reste « erreur … »)."""
    r = subprocess.run([exe], input="\n".join(lignes) + "\n", capture_output=True, text=True, timeout=timeout, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    sorties = r.stdout.splitlines()
    assert len(sorties) == len(lignes), r.stdout + r.stderr
    return [s[3:] if s.startswith("ok ") else s for s in sorties], r.stderr


# --- les trames ----------------------------------------------------------------------------------------------------------

def el(id_, corps):
    return bytes([id_, len(corps)]) + corps


def rsn(akms, caps=0, oui=b"\x00\x0f\xac"):
    corps = b"\x01\x00" + b"\x00\x0f\xac\x04" + b"\x01\x00" + b"\x00\x0f\xac\x04" + bytes([len(akms), 0])
    corps += b"".join(oui + bytes([a]) for a in akms)
    return el(48, corps + bytes([caps & 255, caps >> 8]))


WPA = el(221, b"\x00\x50\xf2\x01\x01\x00\x00\x50\xf2\x02\x01\x00\x00\x50\xf2\x02\x01\x00\x00\x50\xf2\x02")
WPA_ENT = el(221, b"\x00\x50\xf2\x01\x01\x00\x00\x50\xf2\x02\x01\x00\x00\x50\xf2\x02\x01\x00\x00\x50\xf2\x01")

SECURITES = [
    (b"", False, "ouvert"),
    (b"", True, "WEP"),
    (rsn([2]), True, "WPA2"),
    (rsn([2, 8], 0x80), True, "WPA2/WPA3"),
    (rsn([8], 0xC0), True, "WPA3"),
    (rsn([24], 0xC0), True, "WPA3"),
    (rsn([4]), True, "WPA2"),
    (rsn([6]), True, "WPA2"),
    (WPA, True, "WPA"),
    (WPA + rsn([2]), True, "WPA/WPA2"),
    (WPA_ENT, True, "WPA-Entreprise"),
    (rsn([1]), True, "WPA2-Entreprise"),
    (rsn([5], 0xC0), True, "WPA3-Entreprise"),
    (rsn([1, 5], 0x80), True, "WPA2/WPA3-Entreprise"),
    (rsn([5], 0x80), True, "WPA2-Entreprise"),
    (rsn([12], 0xC0), True, "WPA3-Entreprise 192 bits"),
    (rsn([18], 0xC0), False, "OWE"),
    (rsn([2, 1]), True, "WPA2, WPA2-Entreprise"),
    (rsn([1], oui=b"\x00\x50\xf2"), True, "autre"),
    (el(48, b"\x01\x00"), True, "WPA2-Entreprise"),        # la version seule : les suites par défaut, 802.1X
    (el(48, b""), True, "autre"),                          # pas même une version
    (el(48, b"\x01\x00\x00\x0f\xac\x04\x05\x00"), True, "autre"),   # cinq suites annoncées, aucune là
    (rsn([2]) + b"\x00\x20AB", True, "WPA2"),              # un élément coupé après le RSN
    (b"\x30\x40\x01\x00", True, "WEP"),                    # un RSN coupé : illisible, il ne compte pas
]


@pytest.mark.parametrize("ies,privacy,attendu", SECURITES)
def test_securite(banc, ies, privacy, attendu):
    """La sécurité qu'annoncent les éléments RSN et WPA : personnel (PSK, SAE) ou entreprise (802.1X), WPA, WPA2, WPA3,
    leurs mélanges, OWE ; sans eux, WEP ou ouvert selon le bit « privacy » ; une liste abîmée ne déborde pas."""
    (r,), _ = demande(banc, [f"ie {ies.hex() or '-'} {int(privacy)}"])
    assert deh(r.split()[1]) == attendu


@pytest.mark.parametrize("octets,attendu", [
    (b"Livebox-1234", "Livebox-1234"),
    ("Café".encode("utf-8"), "Café"),
    ("📶 réseau".encode("utf-8"), "📶 réseau"),
    (b"\x00" * 8, ""),                 # un réseau caché : des zéros
    (b"Vieux\xff", "Vieux\\xff"),      # un octet qui n'est pas de l'UTF-8
    (b"a\x07b", "a\\x07b"),            # un caractère de commande
    (b"a\\b", "a\\x5cb"),              # la barre oblique, écrite elle aussi, pour que \x ne soit pas ambigu
    (b"\xc0\x80", "\\xc0\\x80"),       # trop long pour son caractère
    (b"\xed\xa0\x80", "\\xed\\xa0\\x80"),   # une moitié de paire UTF-16
    (b"ab\xc3", "ab\\xc3"),            # une séquence coupée
])
def test_ssid(banc, octets, attendu):
    (r,), _ = demande(banc, [f"ssid {octets.hex()}"])
    assert deh(r) == attendu


def test_ssid_des_elements(banc):
    """Le SSID est l'élément 0 ; vide (« vide »), il dit un réseau caché ; sans lui, rien (« - ») ; un élément qui annonce
    plus d'octets qu'il n'en reste arrête la lecture."""
    lignes = [f"ie {(el(1, b'xy') + el(0, b'Mon reseau')).hex()} 0", f"ie {el(0, b'').hex()} 0", f"ie {el(3, b'x').hex()} 0", "ie 0028414243 0"]
    r, _ = demande(banc, lignes)
    assert [x.split()[0] for x in r] == [h("Mon reseau"), "vide", "-", "-"]


@pytest.mark.parametrize("mhz,canal,bande", [
    (2412, 1, "2,4 GHz"), (2437, 6, "2,4 GHz"), (2472, 13, "2,4 GHz"), (2484, 14, "2,4 GHz"),
    (5180, 36, "5 GHz"), (5500, 100, "5 GHz"), (5825, 165, "5 GHz"), (5885, 177, "5 GHz"), (4920, 184, "5 GHz"),
    (5955, 1, "6 GHz"), (5935, 2, "6 GHz"), (6115, 33, "6 GHz"), (7115, 233, "6 GHz"),
    (58320, 1, "60 GHz"), (62640, 3, "60 GHz"), (900, 0, ""), (0, 0, ""), (3000, 0, ""),
])
def test_canaux(banc, mhz, canal, bande):
    (r,), _ = demande(banc, [f"canal {mhz}"])
    assert r.split()[0] == str(canal) and deh(r.split()[1]) == bande


@pytest.mark.parametrize("texte,attendu", [
    ("3C-A6-2F-12-34-56", "3c:a6:2f:12:34:56"), ("3ca62f123456", "3c:a6:2f:12:34:56"), (" 3c:a6:2f:12:34:56 ", "3c:a6:2f:12:34:56"),
    ("3ca6.2f12.3456", "3c:a6:2f:12:34:56"), ("Livebox-1234", ""), ("3c:a6:2f:12:34", ""), ("3c:a6:2f:12:34:5g", ""),
])
def test_bssid(banc, texte, attendu):
    (r,), _ = demande(banc, [f"bssid {h(texte)}"])
    assert deh(r) == attendu


def test_choix_et_tri(banc):
    """L'interface désignée : vide, la première ; un numéro ; le nom, sans casse ; une partie du nom. Et le tri des
    réseaux : du plus fort au plus faible, un RSSI inconnu à la fin, puis le nom, puis le BSSID."""
    noms = " ".join(h(n) for n in ["wlan0", "wlp3s0", "Intel(R) Wi-Fi 6 AX201"])
    r, _ = demande(banc, [f"choisir - {noms}", f"choisir {h('1')} {noms}", f"choisir {h('WLP3S0')} {noms}", f"choisir {h('ax201')} {noms}",
                          f"choisir {h('wl')} {noms}", f"choisir {h('3')} {noms}", f"choisir {h('eth0')} {noms}", f"choisir {h('0')} {h('wlan0')}",
                          f"choisir {h('1')} {h('wlan0')}", "choisir -"])
    assert r[:5] == ["0", "1", "1", "2", "0"]
    assert r[5] == "erreur il n'y a pas d'interface Wi-Fi numéro 3 : les numéros vont de 0 à 2"
    assert r[6] == "erreur l'interface Wi-Fi « eth0 » n'existe pas ; il y a : « wlan0 », « wlp3s0 », « Intel(R) Wi-Fi 6 AX201 »"
    assert r[7] == "0" and r[8] == "erreur il n'y a pas d'interface Wi-Fi numéro 1 : la seule porte le numéro 0"
    assert r[9] == "erreur aucune interface Wi-Fi"
    reseaux = [("-70", "B", "02"), ("nan", "A", "01"), ("-40", "Z", "09"), ("-70", "A", "05"), ("-70", "A", "03")]
    (t,), _ = demande(banc, ["trier " + " ".join(f"{r_},{h(n)},{h(b)}" for r_, n, b in reseaux)])
    assert [deh(x) for x in t.split()] == ["09", "03", "05", "02", "01"]


# --- les calculs ---------------------------------------------------------------------------------------------------------

def test_puissance(banc):
    (a, b), _ = demande(banc, ["dbm 0 -30 20 -90 3", "mw 1 0.001 100 0 -1 2"])
    assert np.allclose([float(v) for v in a.split()], [1, 1e-3, 100, 1e-9, 10 ** 0.3], rtol=1e-15)
    v = [float(x) for x in b.split()]
    assert np.allclose(v[:3], [0, -30, 20], atol=1e-12) and v[3] == -math.inf and math.isnan(v[4]) and v[5] == pytest.approx(10 * math.log10(2), abs=1e-14)


def naif(x, methode, n):
    """Le lissage tel qu'on l'écrirait d'abord : la fenêtre des n dernières mesures, les NaN sautés."""
    out, s, a = [], math.nan, 2 / (n + 1)
    for k in range(len(x)):
        v = [e for e in x[max(0, k - n + 1):k + 1] if not math.isnan(e)]
        if methode == "moyenne glissante":
            out.append(sum(v) / len(v) if v else math.nan)
        elif methode == "médiane glissante":
            out.append(float(np.median(v)) if v else math.nan)
        else:
            s = x[k] if math.isnan(s) else (s if math.isnan(x[k]) else (1 - a) * s + a * x[k])
            out.append(s)
    return out


@pytest.mark.parametrize("methode", ["moyenne glissante", "médiane glissante", "exponentielle"])
def test_lissage(banc, methode):
    """Les trois lissages comparés au calcul naïf, sur des mesures bruitées dont certaines manquent (NaN), et des fenêtres
    de 1 à 400 ; une fenêtre hors de 1 à 1 000 000, ou une méthode inconnue, refusée."""
    rng = np.random.default_rng(53)
    lignes, attendus = [], []
    for n in (1, 2, 3, 5, 10, 64, 400):
        x = list(-60 + 6 * rng.standard_normal(700))
        for k in rng.choice(700, 40, replace=False):
            x[k] = math.nan
        x[:3] = [math.nan] * 3
        lignes.append(f"lisser {h(methode)} {n} {liste(x)}")
        attendus.append(naif(x, methode, n))
    r, _ = demande(banc, lignes + [f"lisser {h(methode)} 0 1,2", f"lisser {h(methode)} 1000001 1", f"lisser {h('moyenne')} 3 1", f"lisser {h(methode)} 3 -"])
    for obtenu, attendu in zip(r, attendus):
        assert np.allclose(nombres(obtenu), attendu, rtol=1e-12, atol=1e-9, equal_nan=True)
    assert r[-4] == "erreur la fenêtre est un nombre de mesures, de 1 à 1 000 000 (ici : 0)"
    assert r[-3] == "erreur la fenêtre est un nombre de mesures, de 1 à 1 000 000 (ici : 1000001)"
    assert r[-2] == "erreur méthode de lissage inconnue : « moyenne » (exponentielle, moyenne glissante, médiane glissante)"
    assert r[-1] == "-"


def test_lissage_pas_a_pas(banc):
    """Un pas de la moyenne exponentielle : NaN au départ, la mesure ; une mesure NaN, le lissé tel quel ; une valeur
    infinie reste infinie, sans NaN."""
    r, _ = demande(banc, ["pas nan -60 5", "pas -60 -66 5", "pas -60 nan 5", "pas -60 -66 1", "pas -inf -60 3", "pas -60 -50 0"])
    assert [float(v) for v in r[:5]] == [-60, pytest.approx(-62), -60, -66, -math.inf]
    assert r[5].startswith("erreur la fenêtre")


def test_distance_et_modele(banc):
    """Le modèle log-distance dans les deux sens, contre la formule ; et ses refus."""
    lignes, attendus = [], []
    for rssi, a, n in ((-60, -40, 2.0), (-40, -40, 2.7), (-75.5, -38, 3.3), (-90, -45, 2.2)):
        lignes.append(f"distance {rssi} {a} {n}")
        attendus.append(10 ** ((a - rssi) / (10 * n)))
    for d, a, n in ((1, -40, 2), (10, -40, 2), (3.7, -41.5, 2.9)):
        lignes.append(f"attendu {d} {a} {n}")
        attendus.append(a - 10 * n * math.log10(d))
    r, _ = demande(banc, lignes + ["distance nan -40 2", "attendu nan -40 2", "distance -60 -40 0", "distance -60 nan 2", "attendu 0 -40 2",
                                   "attendu -1 -40 2"])
    assert np.allclose([float(v) for v in r[:7]], attendus, rtol=1e-14)
    assert math.isnan(float(r[7])) and math.isnan(float(r[8]))
    assert r[9] == "erreur l'exposant n doit être un nombre positif : 2 en espace libre, de 2,5 à 4 dans un bâtiment (ici : 0)"
    assert r[10] == "erreur le RSSI à 1 m doit être un nombre de dBm, comme −40 (ici : nan)"
    assert r[11] == "erreur la distance doit être positive, en mètres (ici : 0)"
    assert r[12] == "erreur la distance doit être positive, en mètres (ici : -1)"


def test_calibrage(banc):
    """Le modèle ajusté à des mesures bruitées : le RSSI à 1 m, l'exposant et l'écart type, comparés à numpy.polyfit ;
    les paires au RSSI NaN sautées ; les refus."""
    rng = np.random.default_rng(7)
    d = np.repeat([1, 2, 4, 8, 16], 6).astype(float)
    rssi = -41 - 10 * 2.8 * np.log10(d) + 3 * rng.standard_normal(d.size)
    rssi_nan = rssi.copy()
    rssi_nan[[3, 17]] = math.nan
    r, _ = demande(banc, [f"calibrer {liste(d)} {liste(rssi)}", f"calibrer {liste(d)} {liste(rssi_nan)}", "calibrer 1,2 -40,-46",
                          "calibrer 1,2,3 -40,-46", "calibrer 1,0 -40,-46", "calibrer 2,2,2 -50,-51,-52", "calibrer 1,2 -40,-inf"])
    for ligne, (dd, rr) in ((r[0], (d, rssi)), (r[1], (d[~np.isnan(rssi_nan)], rssi_nan[~np.isnan(rssi_nan)]))):
        a, n, sigma, used = ligne.split()
        pente, origine = np.polyfit(np.log10(dd), rr, 1)
        residus = rr - (origine + pente * np.log10(dd))
        assert float(a) == pytest.approx(origine, abs=1e-9) and float(n) == pytest.approx(-pente / 10, abs=1e-10)
        assert float(sigma) == pytest.approx(math.sqrt((residus ** 2).sum() / (dd.size - 2)), abs=1e-9) and int(used) == dd.size
    assert float(r[0].split()[1]) == pytest.approx(2.8, abs=0.25)
    a, n, sigma, used = r[2].split()
    assert (float(a), float(n), float(sigma), used) == (pytest.approx(-40), pytest.approx(6 / 10 / math.log10(2)), 0.0, "2")
    assert r[3] == "erreur il faut autant de distances que de RSSI (ici : 3 distances et 2 RSSI)"
    assert r[4] == "erreur la distance n° 1 doit être positive, en mètres (ici : 0)"
    assert r[5] == "erreur il faut des mesures à au moins deux distances différentes (ici : 1)"
    assert r[6] == "erreur le RSSI n° 1 n'est pas un nombre fini (-inf)"


def trilateration_scipy(x, y, d):
    """La référence : scipy.optimize.least_squares, de plusieurs départs ; la meilleure solution."""
    x, y, d = map(np.asarray, (x, y, d))

    def f(p):
        return np.hypot(p[0] - x, p[1] - y) - d

    best = None
    for depart in ([x.mean(), y.mean()], [x.min() - 5, y.min() - 5], [x.max() + 5, y.max() + 5], [x.min() - 5, y.max() + 5]):
        s = optimize.least_squares(f, depart, xtol=1e-15, ftol=1e-15, gtol=1e-15)
        if best is None or s.cost < best.cost:
            best = s
    return best.x, math.sqrt(2 * best.cost / x.size)


def test_trilateration(banc):
    """La position d'après des distances exactes (retrouvée à 1e-9 près, l'écart nul), bruitées (comme scipy), de trois à
    huit points d'accès ; une distance NaN qui écarte son point ; les refus : longueurs, moins de trois, alignés,
    confondus, distance négative, position non finie."""
    rng = np.random.default_rng(11)
    cas = []
    for k in range(40):
        m = 3 + k % 6
        x, y = rng.uniform(-20, 20, m), rng.uniform(-15, 15, m)
        p = rng.uniform(-10, 10, 2)
        d = np.hypot(p[0] - x, p[1] - y)
        if k % 2:
            d = np.abs(d + rng.normal(0, 0.8, m))
        cas.append((x, y, d, p, k % 2 == 0))
    lignes = [f"trilaterer {liste(x)} {liste(y)} {liste(d)}" for x, y, d, _, _ in cas]
    refus = ["trilaterer 0,10,0 0,0,8 5,5", "trilaterer 0,10 0,0 5,5", "trilaterer 0,5,10 0,0,0 5,5,5", "trilaterer 1,1,1 2,2,2 3,3,3",
             "trilaterer 0,10,0 0,0,8 5,-1,5", "trilaterer 0,nan,0 0,0,8 5,5,5", "trilaterer 0,10,0,5 0,0,8,8 6.4031242374328485,6.4031242374328485,6.4031242374328485,nan",
             "trilaterer 0,10,0,5 0,0,8,8 5,nan,5,nan"]
    r, _ = demande(banc, lignes + refus)
    for ligne, (x, y, d, p, exact) in zip(r, cas):
        px, py, ecart = (float(v) for v in ligne.split())
        if exact:
            assert (px, py) == (pytest.approx(p[0], abs=1e-9), pytest.approx(p[1], abs=1e-9)) and ecart < 1e-9, (ligne, p)
        else:
            q, e = trilateration_scipy(x, y, d)
            assert (px, py) == (pytest.approx(q[0], abs=1e-6), pytest.approx(q[1], abs=1e-6)) and ecart == pytest.approx(e, abs=1e-9), (ligne, q, e)
    assert r[-8] == "erreur il faut autant d'abscisses, d'ordonnées et de distances (ici : 3, 3 et 2)"
    assert r[-7] == "erreur il faut au moins trois points d'accès dont la distance est connue (ici : 2)"
    assert r[-6].startswith("erreur les points d'accès sont alignés : la position aurait deux solutions")
    assert r[-5] == "erreur les points d'accès sont tous au même endroit : la position n'est pas déterminée"
    assert r[-4] == "erreur la distance n° 1 doit être positive ou nulle, en mètres (ici : -1)"
    assert r[-3] == "erreur la position du point d'accès n° 1 n'est pas un nombre fini (nan ; 0)"
    px, py, ecart = (float(v) for v in r[-2].split())   # le quatrième point, sans distance, écarté : (5, 4), à 6,40 m des trois autres
    assert (px, py) == (pytest.approx(5, abs=1e-9), pytest.approx(4, abs=1e-9)) and ecart < 1e-9
    assert r[-1] == "erreur il faut au moins trois points d'accès dont la distance est connue (ici : 2)"


# --- nl80211, contre le vrai noyau et contre le faux -----------------------------------------------------------------

def test_vrai_noyau_sans_wifi(banc):
    """Le noyau de cette machine n'a pas nl80211 : aucune interface, et un balayage dit pourquoi."""
    r, _ = demande(banc, ["interfaces", "balayer - 1", "connexion -"])
    assert r[0] == "-"
    assert r[1] == r[2] == "erreur aucune interface Wi-Fi : le noyau n'a pas nl80211 (pas de carte Wi-Fi, ou pas de pilote pour elle)"


ATTENDUS = [
    ("Livebox-1234", "3c:a6:2f:12:34:56", -48, 2437, 6, "2,4 GHz", "WPA2/WPA3", 0.12),
    ("Livebox-1234", "3c:a6:2f:12:34:57", -61.5, 5500, 100, "5 GHz", "WPA2/WPA3", 0.3),
    ("Labo", "00:1b:2c:3d:4e:5f", -66, 5955, 1, "6 GHz", "WPA3-Entreprise 192 bits", 0.05),
    ("", "02:11:22:33:44:55", -70.25, 5180, 36, "5 GHz", "WPA2", 1),
    ("", "00:99:88:77:66:55", -75, 2422, 3, "2,4 GHz", "WEP", 0.9),
    ("Café du coin", "a0:b1:c2:d3:e4:f5", -80, 2412, 1, "2,4 GHz", "ouvert", 4),
    ("Ancien", "00:14:6c:aa:bb:cc", -85.5, 2484, 14, "2,4 GHz", "WPA/WPA2", 2.5),
    ("Vieux\\xff", "00:0c:41:01:02:03", -90, 2462, 11, "2,4 GHz", "WEP", 1.5),
    ("SansSignal", "00:22:33:44:55:66", math.nan, 5745, 149, "5 GHz", "OWE", 0.7),
]


def reseaux(ligne):
    t = ligne.split()
    n = int(t[0])
    out = []
    for k in range(n):
        nom, bssid, rssi, freq, canal, bande, sec, age = t[1 + 8 * k:9 + 8 * k]
        out.append((deh(nom), bssid, float(rssi), int(freq), int(canal), deh(bande), deh(sec), float(age)))
    return out


def egaux(obtenu, attendu):
    assert len(obtenu) == len(attendu), obtenu
    for o, a in zip(obtenu, attendu):
        assert o[:2] == a[:2] and o[3:7] == a[3:7], (o, a)
        assert (math.isnan(o[2]) and math.isnan(a[2])) or o[2] == a[2], (o, a)
        assert o[7] == pytest.approx(a[7], abs=0.05), (o, a)


def scene(faux_, tmp_path, **reglages):
    env = dict(os.environ, LD_PRELOAD=faux_, FAUX_NL80211_JOURNAL=str(tmp_path / "journal.log"))
    for k, v in reglages.items():
        env["FAUX_NL80211_" + k.upper()] = str(v)
    if os.path.exists(env["FAUX_NL80211_JOURNAL"]):
        os.remove(env["FAUX_NL80211_JOURNAL"])
    return env


def journal(tmp_path):
    p = tmp_path / "journal.log"
    return p.read_text(encoding="utf-8").splitlines() if p.exists() else []


def discipline(lignes):
    assert [l for l in lignes if l.startswith("FAUTE")] == [], lignes
    assert lignes.count("socket") == lignes.count("close"), lignes


def test_faux_balayage(banc, faux, tmp_path):
    """Contre le faux noyau : la famille nl80211 trouvée, l'interface listée, le groupe « scan » rejoint avant de
    déclencher le balayage, sa fin attendue (le début, diffusé aussi, ignoré), puis le dump lu : neuf points d'accès (celui
    sans BSSID sauté), du plus fort au plus faible, leur nom (caché : vide ; un octet hors UTF-8 écrit \\xff ; des
    éléments abîmés : vide), leur canal et leur bande, leur sécurité, leur âge (SEEN_MS_AGO, ou LAST_SEEN_BOOTTIME). Sans
    nouveau balayage, rien n'est déclenché. Chaque socket est refermée."""
    env = scene(faux, tmp_path)
    r, err = demande(banc, ["interfaces", "balayer - 1", "balayer - 0"], env=env)
    assert r[0] == h("wlan0") and err == ""
    egaux(reseaux(r[1]), ATTENDUS)
    egaux(reseaux(r[2]), ATTENDUS)
    j = journal(tmp_path)
    discipline(j)
    assert j == ["socket", "requete GETFAMILY nl80211", "requete GET_INTERFACE dump", "close",
                 "socket", "requete GETFAMILY nl80211", "requete GET_INTERFACE dump", "groupe 6", "requete TRIGGER_SCAN ifindex=3",
                 "requete GET_SCAN dump ifindex=3", "close",
                 "socket", "requete GETFAMILY nl80211", "requete GET_INTERFACE dump", "requete GET_SCAN dump ifindex=3", "close"]


def test_faux_connexion(banc, faux, tmp_path):
    """Le point d'accès associé, son signal et son débit par GET_STATION (−52 dBm, 866,7 Mbit/s) ; sans station, ceux du
    balayage ; sans association, « non connectée »."""
    r, _ = demande(banc, ["connexion -"], env=scene(faux, tmp_path))
    assert r[0] == f"1 {h('Livebox-1234')} 3c:a6:2f:12:34:56 -52 2437 6 {h('2,4 GHz')} {h('WPA2/WPA3')} 866.70000000000005"
    discipline(journal(tmp_path))
    r, _ = demande(banc, ["connexion -"], env=scene(faux, tmp_path, station="absente"))
    assert r[0] == f"1 {h('Livebox-1234')} 3c:a6:2f:12:34:56 -48 2437 6 {h('2,4 GHz')} {h('WPA2/WPA3')} 0"
    r, _ = demande(banc, ["connexion -"], env=scene(faux, tmp_path, deconnecte=1))
    assert r[0] == "0 - - 0 0 0 - - 0"
    discipline(journal(tmp_path))


@pytest.mark.parametrize("mode,attendu,declenche", [
    ("eperm", None, True),
    ("ebusy", None, True),
    ("abort", None, True),
    ("autre", None, True),
    ("enetdown", "erreur l'interface Wi-Fi « wlan0 » est éteinte : allumez le Wi-Fi (ou « ip link set wlan0 up »)", True),
    ("erfkill", "erreur le Wi-Fi est coupé (mode avion, ou un interrupteur : rfkill) : « wlan0 » ne peut pas balayer", True),
])
def test_faux_declenchement(banc, faux, tmp_path, mode, attendu, declenche):
    """Un balayage refusé faute de droits (EPERM : les réseaux déjà vus), déjà en cours (EBUSY : sa fin attendue),
    interrompu (SCAN_ABORTED), la fin d'une autre interface (ignorée) ; une interface éteinte, une radio coupée : l'erreur
    dit quoi faire."""
    r, _ = demande(banc, ["balayer - 1"], env=scene(faux, tmp_path, declenche=mode))
    if attendu:
        assert r[0] == attendu
    else:
        egaux(reseaux(r[0]), ATTENDUS)
    j = journal(tmp_path)
    discipline(j)
    assert ("requete TRIGGER_SCAN ifindex=3" in j) == declenche


def test_faux_attentes(banc, faux, tmp_path):
    """La fin d'un balayage diffusée 400 ms après : attendue. Un groupe « scan » absent : pas de balayage déclenché (sa fin
    passerait inaperçue). Une fin qui ne vient jamais : dix secondes, puis les réseaux tels qu'ils sont."""
    import time
    t = time.monotonic()
    r, _ = demande(banc, ["balayer - 1"], env=scene(faux, tmp_path, delai_ms=400))
    assert 0.35 < time.monotonic() - t < 5
    egaux(reseaux(r[0]), ATTENDUS)
    discipline(journal(tmp_path))
    r, _ = demande(banc, ["balayer - 1"], env=scene(faux, tmp_path, sans_groupe=1))
    egaux(reseaux(r[0]), ATTENDUS)
    assert "requete TRIGGER_SCAN ifindex=3" not in journal(tmp_path)
    t = time.monotonic()
    r, _ = demande(banc, ["balayer - 1"], env=scene(faux, tmp_path, declenche="jamais"), timeout=60)
    assert 9.5 < time.monotonic() - t < 20
    egaux(reseaux(r[0]), ATTENDUS)
    discipline(journal(tmp_path))


def test_faux_interfaces(banc, faux, tmp_path):
    """Les interfaces en mode station seulement (ni point d'accès ni moniteur) ; une interface choisie par une partie de
    son nom ; aucune ; pas de nl80211 ; netlink refusé."""
    env = scene(faux, tmp_path, interfaces="wlan0,wlp3s0:2,ap0:3,mon0:6,p2p0:8")
    r, _ = demande(banc, ["interfaces", f"balayer {h('wlp')} 0", f"balayer {h('ap0')} 0"], env=env)
    assert [deh(x) for x in r[0].split()] == ["wlan0", "wlp3s0", "p2p0"]
    assert len(reseaux(r[1])) == 9 and "requete GET_SCAN dump ifindex=4" in journal(tmp_path)
    assert r[2] == "erreur l'interface Wi-Fi « ap0 » n'existe pas ; il y a : « wlan0 », « wlp3s0 », « p2p0 »"
    r, _ = demande(banc, ["interfaces", "balayer - 1"], env=scene(faux, tmp_path, interfaces="aucune"))
    assert r == ["-", "erreur aucune interface Wi-Fi : le noyau a nl80211, mais aucune interface en mode station (carte retirée ou désactivée ?)"]
    r, _ = demande(banc, ["interfaces", "connexion -"], env=scene(faux, tmp_path, sans=1))
    assert r == ["-", "erreur aucune interface Wi-Fi : le noyau n'a pas nl80211 (pas de carte Wi-Fi, ou pas de pilote pour elle)"]
    r, _ = demande(banc, ["interfaces"], env=scene(faux, tmp_path, refuse=1))
    assert r == ["erreur le Wi-Fi du noyau n'est pas joignable : la socket netlink ne s'ouvre pas (Address family not supported by protocol)"]
    discipline(journal(tmp_path))


@pytest.mark.parametrize("paquet", [1, 2, 20])
def test_faux_datagrammes(banc, faux, tmp_path, paquet):
    """Un message par datagramme, ou beaucoup : la lecture est la même."""
    r, _ = demande(banc, ["balayer - 1", "connexion -"], env=scene(faux, tmp_path, paquet=paquet))
    egaux(reseaux(r[0]), ATTENDUS)
    assert r[1].startswith("1 ")
    discipline(journal(tmp_path))


def test_faux_sous_asan(tmp_path):
    """Le transport, le banc et le faux noyau liés ensemble, sous ASan et UBSan : aucune faute de mémoire, dans aucune
    scène."""
    exe = compile_(tmp_path, "banc_san", [os.path.join(HERE, "banc_wifi.cpp"), CALC, TRANSPORT, FAUX], *ASAN)
    for reglages in ({}, {"declenche": "ebusy", "paquet": 1}, {"declenche": "eperm"}, {"station": "absente"}, {"delai_ms": 200}, {"sans": 1},
                     {"declenche": "abort", "paquet": 20}):
        env = dict(os.environ, ASAN_OPTIONS="detect_leaks=1", FAUX_NL80211_JOURNAL=str(tmp_path / "journal.log"))
        for k, v in reglages.items():
            env["FAUX_NL80211_" + k.upper()] = str(v)
        r = subprocess.run([exe], input="interfaces\nbalayer - 1\nconnexion -\nbalayer - 0\n", capture_output=True, text=True, timeout=120, env=env)
        assert r.returncode == 0 and r.stderr == "", (reglages, r.stderr[-3000:])
    discipline(journal(tmp_path))


# --- Native Wifi : la branche Windows, contre le faux -------------------------------------------------------------------

def banc_windows(d, *flags, source=None, name="banc_wifi_windows"):
    includes = (os.path.dirname(source), RESOURCES, WINSTUB) if source else (RESOURCES, WINSTUB)
    return compile_(d, name, [os.path.join(HERE, "banc_wifi_windows.cpp"), CALC], "-O1", "-g", *flags, includes=includes)


@pytest.fixture(scope="module")
def win(tmp_path_factory):
    return banc_windows(tmp_path_factory.mktemp("banc_wifi_windows"), *WARNINGS[:-1])


def lance(exe, *args):
    r = subprocess.run([exe, *args], capture_output=True, timeout=300)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


@pytest.mark.parametrize("partie", ["interfaces", "balayage", "choix", "notifications", "refus", "abimees", "connexion", "sansdll"])
def test_native_wifi(win, partie):
    """interfaces : leurs noms (UTF-16, une paire, un accent) ; aucune quand le service est arrêté. balayage : WlanScan, sa
    fin attendue par une notification (4,5 s au plus), la liste lue, triée ; la notification désinscrite, la session
    refermée, puis l'événement. choix : un numéro, une partie du nom. notifications : un échec, une fin qui ne vient pas,
    une notification encore en route quand la session se ferme (la fermeture l'attend : ce qu'elle touche vit encore) ;
    l'inscription refusée (4,5 s laissées au balayage). refus : la localisation (Windows 11), la radio coupée, le service
    arrêté, aucune interface, un autre code. abimees : une liste plus courte que son compte, des éléments hors du tampon.
    connexion : le point d'accès, son RSSI, son débit ; sans wlan_intf_opcode_rssi ; hors de la liste ; non connectée.
    sansdll : un Windows sans wlanapi.dll. Chaque partie finit par la discipline : toute mémoire rendue, toute session et
    tout événement refermés, rien de fautif."""
    code, out, err = lance(win, partie)
    assert code == 0 and err == "", out + err


def test_native_wifi_sous_asan(tmp_path):
    exe = banc_windows(tmp_path, *ASAN[1:], name="banc_win_san")
    for partie in ("tout", "sansdll", "hasard"):
        code, out, err = lance(exe, partie)
        assert code == 0 and err == "", out + err[-3000:]


@pytest.mark.parametrize("avant,apres,attendu,asan", [
    # Un bloc de Native Wifi jamais rendu.
    ("        if (p) a.release(p);\n", "", "jamais rendu", False),
    # L'attente déclarée après la session : refermée avant elle, une notification en route la touche.
    ("    Waiter waiter;   // avant la session : la refermer attend la fin d'une notification qui la touche\n    Session s(a);",
     "    Session s(a);\n    Waiter waiter;", "SetEvent sur un événement refermé", False),
    # La notification jamais désinscrite.
    ("        if (listening) a.notify(h, kSourceNone, TRUE, nullptr, nullptr, nullptr, &previous);\n", "", "désinscrit, puis la session refermée", False),
    # Une interface connectée à rien prise pour une erreur.
    ("    if (r == kInvalidState) return c;   // l'interface n'est connectée à rien\n", "", "la connexion ne se lit pas (Native Wifi, code 0x0000139F)", False),
    # La localisation refusée sans le dire.
    ('    case kAccessDenied:\n        return "Windows refuse', '    case 0xFFFFFF:\n        return "Windows refuse', "refus balayage", False),
    # Les paires UTF-16 coupées en deux.
    ("        if (c >= 0xD800 && c <= 0xDBFF && i < max && s[i] >= 0xDC00 && s[i] <= 0xDFFF)", "        if (false)", "sa paire UTF-16", False),
    # Les éléments d'information lus sans regarder les bornes du tampon.
    ("        if (e.ieSize > 0 && e.ieOffset <= left && e.ieSize <= left - e.ieOffset)", "        if (e.ieSize > 0)", "heap-buffer-overflow", True),
    # Une liste lue jusqu'à son compte, au-delà de son tampon.
    ("    const std::size_t count = std::min<std::size_t>(list.count, room);", "    const std::size_t count = list.count; (void)room;", "heap-buffer-overflow", True),
])
def test_native_wifi_le_faux_voit_ce_qu_on_lui_retire(tmp_path, avant, apres, attendu, asan):
    """Le faux Native Wifi n'est pas complaisant : sans ce qui compte, le banc échoue."""
    source = open(TRANSPORT, encoding="utf-8").read()
    assert source.count(avant) == 1, avant
    (tmp_path / "wifi_transport.cpp").write_text(source.replace(avant, apres), encoding="utf-8")
    shutil.copy(os.path.join(RESOURCES, "wifi_transport.h"), tmp_path / "wifi_transport.h")
    exe = banc_windows(tmp_path, *(ASAN[1:] if asan else []), source=str(tmp_path / "wifi_transport.cpp"), name="mutant")
    code, out, err = lance(exe, "tout")
    assert code != 0 and attendu in out + err, (out + err)[-3000:]


@pytest.mark.parametrize("avant,apres,attendu", [
    # Le groupe « scan » rejoint après le déclenchement : sa fin peut passer avant.
    ("    if (f.scanGroup == 0 || !nl.join(f.scanGroup)) return false;\n", "    if (f.scanGroup == 0) return false;\n", "sans le groupe « scan »"),
    # La socket jamais refermée.
    ("        if (fd_ >= 0) ::close(fd_);\n", "", "socket netlink jamais fermée"),
    # Le refus d'un balayage pris pour une réponse.
    ("    const std::uint32_t seq = nl.send(f.id, kCmdTriggerScan, 0, NLM_F_REQUEST | NLM_F_ACK, u32Attr(kAttrIfindex, i.index));",
     "    const std::uint32_t seq = nl.send(f.id, kCmdTriggerScan, 0, NLM_F_REQUEST, u32Attr(kAttrIfindex, i.index));", "TRIGGER_SCAN sans NLM_F_ACK"),
])
def test_nl80211_le_faux_voit_ce_qu_on_lui_retire(tmp_path, faux, avant, apres, attendu):
    """Le faux noyau non plus : une précaution retirée du transport s'y voit comme une faute."""
    source = open(TRANSPORT, encoding="utf-8").read()
    assert source.count(avant) == 1, avant
    (tmp_path / "wifi_transport.cpp").write_text(source.replace(avant, apres), encoding="utf-8")
    shutil.copy(os.path.join(RESOURCES, "wifi_transport.h"), tmp_path / "wifi_transport.h")
    exe = compile_(tmp_path, "mutant", [os.path.join(HERE, "banc_wifi.cpp"), CALC, str(tmp_path / "wifi_transport.cpp")], "-O1",
                   includes=(str(tmp_path), RESOURCES))
    env = scene(faux, tmp_path)
    r = subprocess.run([exe], input="balayer - 1\n", capture_output=True, text=True, timeout=60, env=env)
    assert attendu in "\n".join(journal(tmp_path)) + r.stderr, (r.stdout, r.stderr, journal(tmp_path))


# --- au hasard ----------------------------------------------------------------------------------------------------------

def test_au_hasard_sous_asan(tmp_path):
    """Des trames, des datagrammes de nl80211 et des listes abîmés au hasard, sous ASan et UBSan ; et le lissage comparé au
    calcul naïf. Trois graines de 30 000 tirages."""
    exe = compile_(tmp_path, "fuzz", [os.path.join(HERE, "banc_wifi_fuzz.cpp"), CALC], *ASAN)
    env = dict(os.environ, ASAN_OPTIONS="detect_stack_use_after_return=0:max_allocation_size_mb=1024", FUZZ_ENTREE=str(tmp_path / "entree"))
    for graine in (1, 2, 3):
        r = subprocess.run([exe, str(graine), "30000"], capture_output=True, text=True, timeout=600, env=env)
        assert r.returncode == 0 and "30000 tirages sans faute" in r.stdout and r.stderr == "", (graine, r.stdout[-2000:], r.stderr[-3000:])


# --- la compilation -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("compiler", ["g++", "clang++"])
def test_compilation_sans_avertissement(compiler, tmp_path):
    """Le transport et les calculs se compilent sans le moindre avertissement, sous Linux et (contre les en-têtes
    factices) sous Windows ; et après les macros de <windows.h> (min, max, near, far…)."""
    if not shutil.which(compiler):
        pytest.skip(compiler + " absent")
    for source in (TRANSPORT, CALC):
        r = subprocess.run([compiler, "-std=c++17", "-O2", *WARNINGS, "-I", RESOURCES, "-c", "-o", os.devnull, source], capture_output=True, text=True,
                           timeout=600)
        assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]
    r = subprocess.run([compiler, "-std=c++17", "-fsyntax-only", *WARNINGS, "-D_WIN32=1", "-I", RESOURCES, "-I", WINSTUB, TRANSPORT], capture_output=True,
                       text=True, timeout=600)
    assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]
    avant = tmp_path / "avant.h"
    avant.write_text("".join(f"#include <{h_}>\n" for h_ in ("algorithm", "atomic", "cerrno", "chrono", "cmath", "cstddef", "cstdint", "cstdio", "cstring",
                                                              "functional", "limits", "set", "stdexcept", "string", "utility", "vector")))
    for source in (TRANSPORT, CALC):
        r = subprocess.run([compiler, "-std=c++17", "-fsyntax-only", "-I", RESOURCES, "-include", str(avant), "-include",
                            os.path.join(WINSTUB, "macros_hostiles.h"), source], capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stderr[:4000]


def test_branche_windows_en_32_bits(tmp_path):
    """La disposition des structures de Native Wifi tient en 32 bits comme en 64 : les static_assert le vérifient, compilés
    pour x86 (clang++ -m32), avec la convention __stdcall."""
    if not shutil.which("clang++"):
        pytest.skip("clang++ absent")
    stub = tmp_path / "stub32" / "gnu"
    stub.mkdir(parents=True)
    (stub / "stubs-32.h").write_text("")
    v = sorted(os.listdir("/usr/include/c++"), key=lambda s: [int(x) for x in s.split(".") if x.isdigit()])[-1]
    r = subprocess.run(["clang++", "-m32", "-std=c++17", "-fsyntax-only", "-Wall", "-Wextra", "-Werror", "-Wno-macro-redefined", "-D_WIN32=1",
                        "-D__stdcall=__attribute__((stdcall))", "-isystem", str(tmp_path / "stub32"), "-isystem", f"/usr/include/c++/{v}",
                        "-isystem", f"/usr/include/x86_64-linux-gnu/c++/{v}", "-isystem", "/usr/include/x86_64-linux-gnu", "-I", RESOURCES, "-I", WINSTUB,
                        TRANSPORT], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]
