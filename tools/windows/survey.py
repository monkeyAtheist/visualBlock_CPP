#!/usr/bin/env python3
"""Chaque exemple, généré par un Filaire donné, compilé et lié pour Windows par MinGW-w64 croisé (wincross.py), -Wall -Wextra.
Écrit un rapport JSON : pour chacun, s'il se compile, ses avertissements, s'il est un programme à IHM (sans console).

    python3 tools/windows/survey.py <binaire filaire> <dossier des exemples> <dossier de travail> <rapport.json> [--dev <racine>]

Une dizaine de minutes pour les exemples du dépôt. Il faut x86_64-w64-mingw32-g++ (paquet g++-mingw-w64-x86-64-posix).
"""
import json, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wincross import cross

filaire, exemples, travail, rapport = sys.argv[1:5]
dev = sys.argv[5:]
os.makedirs(travail, exist_ok=True)
res = {}
for nom in sorted(os.listdir(exemples)):
    src = os.path.join(exemples, nom)
    if not os.path.isfile(os.path.join(src, "project.json")):
        continue
    d = os.path.join(travail, nom)
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(src, d)
    t0 = time.time()
    r = subprocess.run([filaire, "gen", *dev, d], capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        res[nom] = {"ok": False, "etape": "gen", "erreur": (r.stdout + r.stderr)[-1500:]}
        continue
    exe = json.load(open(os.path.join(src, "project.json"), encoding="utf-8")).get("name", nom)
    try:
        cible, avertis, gui = cross(d, "prog", opt="-O0")
        res[nom] = {"ok": True, "exe": cible, "avertissements": [(s, e[:600]) for s, e in avertis], "gui": gui, "s": round(time.time() - t0, 1)}
    except SystemExit as e:
        res[nom] = {"ok": False, "etape": "compile", "erreur": str(e)[:6000], "s": round(time.time() - t0, 1)}
    json.dump(res, open(rapport, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(nom, "ok" if res[nom]["ok"] else "ÉCHEC " + res[nom]["etape"], res[nom].get("s"), flush=True)
print("fini :", sum(1 for v in res.values() if v["ok"]), "/", len(res), flush=True)
