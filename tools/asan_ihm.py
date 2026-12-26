"""Pilote le programme à IHM de DemoIHM compilé avec ASan et UBSan, comme le fait sa page : le nom de l'opérateur, des
réglages, des relevés, l'arrêt, le message de fin, la fenêtre fermée. Écrit une ligne de bilan, que tools/asan.sh relit.

    python3 tools/asan_ihm.py <programme> <dossier tests/ de l'arbre>
"""
import os, sys, time
exe, tests = sys.argv[1:3]
sys.path.insert(0, tests)
from test_ihm_transport import Ihm
i = Ihm(exe, env={"FILAIRE_IHM_GRACE_MS": "300"}, traced={"v9": 300})
try:
    b = i.boite(delai=60)
    assert b["kind"] == "input" and b["text"] == "Nom de l'opérateur", b
    i.repond(b["id"], 0, "Zoé")
    i.attend(lambda p: p.valeurs.get("v11", 0) >= 5, 60)
    i.regle("v1", 7.5); i.regle("v2", "x"); i.regle("v5", 1)
    for k in range(3):
        i.regle("v3", True)
        time.sleep(0.3)
    i.attend(lambda p: len(p.valeurs.get("v7", [])) >= 2 and abs(p.valeurs.get("v5", 0) - 7.5) < 0.4, 60)
    i.regle("v4", True)
    b = i.boite(delai=60)
    assert b["kind"] == "message" and "Essai terminé" in b["text"] and "Zoé" in b["text"], b
    i.repond(b["id"], 0)
    i.attend(lambda p: p.fini, 60)
    fermeture = i.dernier.get("closing")
    points = len(i.etat(0)["trails"]["v9"]["p"]) // 2
    i.au_revoir()
    code = i.sortie(60)
finally:
    i.tue()
err = "\n".join(i.erreurs)
rapports = sum(err.count(m) for m in ('ERROR: AddressSanitizer', 'runtime error:', 'ERROR: LeakSanitizer'))
print(f"DemoIHM sous ASan : code {code}, rapports {rapports}, fermeture {fermeture}, relevés {len(i.valeurs['v7'])}, points {points}, sorties {len(i.sorties)}")
if rapports: print(err[-3000:])
