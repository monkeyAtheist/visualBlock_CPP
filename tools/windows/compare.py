#!/usr/bin/env python3
"""Chaque exemple déjà compilé pour Windows (survey.py) est exécuté sous Wine, et sous Linux par le même Filaire : mêmes
sorties ? Sans saisie, vingt secondes au plus chacun. Écrit un rapport JSON.

    python3 tools/windows/compare.py <binaire filaire> <dossier de travail> <rapport.json> [--dev <racine>]

À lancer par tools/windows/comparer.sh, qui démarre et arrête le serveur de Wine. Toutes les sorties ne sont pas les mêmes,
et c'est attendu : textes de la plateforme, hasard et horloge, « sort », fuseau horaire, bureau. Ce qui compte est que la
liste des différences ne change pas d'une version à l'autre sans raison.
"""
import json, os, shutil, subprocess, sys, time
filaire, travail, rapport = sys.argv[1:4]
dev = sys.argv[4:]
env_wine = dict(os.environ, WINEDEBUG="-all")
env_wine.setdefault("WINEPREFIX", os.path.join(os.environ.get("FILAIRE_VERIF", "/tmp/filaire-verif"), "wine-prefix"))
WINE = next((w for w in ("/usr/lib/wine/wine64", shutil.which("wine64") or "", shutil.which("wine") or "") if w and os.path.exists(w)), "wine64")
res = {}

def lance(cmd, cwd, env=None):
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=20, env=env)
        return r.returncode, r.stdout.decode("utf-8", "replace").replace("\r\n", "\n"), r.stderr.decode("utf-8", "replace").replace("\r\n", "\n"), round(time.time() - t0, 1)
    except subprocess.TimeoutExpired as e:
        return "délai", (e.stdout or b"").decode("utf-8", "replace").replace("\r\n", "\n"), (e.stderr or b"").decode("utf-8", "replace").replace("\r\n", "\n"), 20

for nom in sorted(os.listdir(travail)):
    d = os.path.join(travail, nom)
    win = os.path.join(d, "build", "bin", "prog.exe")
    if not os.path.isfile(win):
        continue
    b = subprocess.run([filaire, "build", *dev, d], capture_output=True, text=True, timeout=600)
    if b.returncode != 0:
        res[nom] = {"linux": "ne se compile pas", "detail": (b.stdout + b.stderr)[-600:]}
        continue
    exe = [l for l in b.stdout.splitlines() if l.startswith("Exécutable")][-1].split(" : ", 1)[1].strip()
    L = lance([exe], d)
    W = lance([WINE, win], d, env_wine)
    same = L[0] == W[0] and L[1] == W[1]
    res[nom] = {"pareil": same, "linux": {"code": L[0], "sortie": L[1][:3000], "erreurs": L[2][:800], "s": L[3]}, "wine": {"code": W[0], "sortie": W[1][:3000], "erreurs": W[2][:800], "s": W[3]}}
    json.dump(res, open(rapport, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(nom, "pareil" if same else "DIFFÉRENT", L[0], W[0], flush=True)
print("fini :", sum(1 for v in res.values() if v.get("pareil")), "/", len(res), flush=True)
