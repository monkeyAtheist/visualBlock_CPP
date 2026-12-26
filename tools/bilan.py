"""Le bilan d'une passe (ou de deux) : relit le resume.log de tools/passe.sh, compte les suites et les essais, et nomme les
suites qui n'ont pas tout passé.

    python3 tools/bilan.py <journaux>/resume.log

Rend 0 si chaque suite finit par « N passed » (avec ou sans « skipped »), sans « failed » ni « error ». Les essais passés
d'une suite qui a aussi des échecs sont comptés avec les autres : le total est celui des essais passés, pas celui des
suites sans échec.
"""
import re
import sys

passes = {}
ordre = []
for ligne in open(sys.argv[1], encoding='utf-8', errors='replace'):
    m = re.match(r'^(dev|autonome) (test_\S+) : (.*)$', ligne.rstrip('\n'))
    if not m:
        continue
    passe, suite, fin = m.groups()
    if passe not in passes:
        passes[passe] = []
        ordre.append(passe)
    passes[passe].append((suite, fin))

mauvais = 0
for passe in ordre:
    suites = passes[passe]
    total = sautes = echecs = 0
    douteuses = []
    for suite, fin in suites:
        compte = {mot: int(n) for n, mot in re.findall(r'\b(\d+) (passed|skipped|failed|errors?)\b', fin)}
        total += compte.get('passed', 0)
        sautes += compte.get('skipped', 0)
        echecs += compte.get('failed', 0) + compte.get('error', 0) + compte.get('errors', 0)
        if 'passed' not in compte or re.search(r'failed|error', fin, re.I):
            douteuses.append(f"{suite} : {fin[:160]}")
    print(f"passe {passe} : {len(suites)} suites, {total} essais passés, {echecs} en échec, {sautes} sautés, {len(douteuses)} suite(s) à regarder")
    for d in douteuses:
        print("   ", d)
    mauvais += len(douteuses)
if not ordre:
    print("aucune suite dans ce journal")
    mauvais = 1
sys.exit(1 if mauvais else 0)
