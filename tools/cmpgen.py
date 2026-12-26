"""Le C++ que deux versions de Filaire génèrent pour les mêmes projets, comparé fichier par fichier : identique, identique au
numéro de version près, ou autre. C'est ainsi qu'on voit ce qu'une version change dans le code généré des projets qui ne
se servent pas de ce qu'elle apporte — d'ordinaire : rien, hors le numéro.

    python3 tools/cmpgen.py <arbre de l'ancienne> <arbre de la nouvelle> <travail> [--face Projet:VI …]

Chaque arbre est celui d'une version figée, avec son outil dans out/filaire (tools/figer.sh puis tools/controles.sh, ou
tools/construire.sh). Les projets comparés sont les exemples de l'ancienne ; chaque « --face Projet:VI » ajoute un VI exécuté
seul (gen --face). Les exemples que la nouvelle a modifiés sont nommés d'abord : leur C++ change pour cette raison-là.
"""
import collections
import os
import re
import shutil
import subprocess
import sys

args = sys.argv[1:]
faces = []
while '--face' in args:
    k = args.index('--face')
    faces.append(tuple(args[k + 1].split(':', 1)))
    del args[k:k + 2]
OLDROOT, NEWROOT, D = (os.path.abspath(a) for a in args[:3])
OLD, NEW = os.path.join(OLDROOT, 'out', 'filaire'), os.path.join(NEWROOT, 'out', 'filaire')
EXOLD, EXNEW = os.path.join(OLDROOT, 'examples'), os.path.join(NEWROOT, 'examples')


def version(exe):
    return subprocess.run([exe, '--version'], capture_output=True, text=True, timeout=30).stdout.split()[-1]


VA, VB = version(OLD), version(NEW)
names = sorted(n for n in os.listdir(EXOLD) if os.path.isfile(os.path.join(EXOLD, n, 'project.json')))
print(f'exemples de la {VA} :', len(names), f'; dans la {VB} :', len(os.listdir(EXNEW)))
moved = []
for name in names:
    for root, _, fs in os.walk(os.path.join(EXOLD, name)):
        for f in fs:
            a = os.path.join(root, f)
            b = os.path.join(EXNEW, os.path.relpath(a, EXOLD))
            if not os.path.exists(b) or open(a, 'rb').read() != open(b, 'rb').read():
                moved.append(os.path.relpath(a, EXOLD))
print(f"fichiers d'exemple changés depuis la {VA} :", moved)
shutil.rmtree(D, ignore_errors=True)
for side, exe, dev in (('a', OLD, OLDROOT), ('b', NEW, NEWROOT)):
    for name in names:
        dst = os.path.join(D, side, name)
        shutil.copytree(os.path.join(EXOLD, name), dst, ignore=shutil.ignore_patterns('build'))
        r = subprocess.run([exe, 'gen', '--dev', dev, dst], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, (side, name, r.stdout, r.stderr)
    for name, vi in faces:
        dst = os.path.join(D, side + 'f', name + '_' + vi)
        shutil.copytree(os.path.join(EXOLD, name), dst, ignore=shutil.ignore_patterns('build'))
        r = subprocess.run([exe, 'gen', '--dev', dev, dst, '--face', vi], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, (side, name, vi, r.stdout, r.stderr)


def compare(left, right, which, label):
    same, numero, other, only = [], [], [], []
    for name in which:
        ga, gb = (os.path.join(D, s, name, 'build', 'gen') for s in (left, right))
        fa, fb = set(os.listdir(ga)), set(os.listdir(gb))
        only += [f'{name}/{f}' for f in sorted(fa ^ fb)]
        for f in sorted(fa & fb):
            ta = open(os.path.join(ga, f), encoding='utf-8').read()
            tb = open(os.path.join(gb, f), encoding='utf-8').read()
            (same if ta == tb else numero if ta.replace(VA, VB) == tb else other).append(f'{name}/{f}')
    print(f'--- {label}')
    print('fichiers communs :', len(same) + len(numero) + len(other), '; identiques :', len(same), '; au numéro de version près :', len(numero))
    print('autres :', len(other), dict(collections.Counter(x.split('/', 1)[1] for x in other)))
    print("d'un seul côté :", len(only), dict(collections.Counter(x.split('/', 1)[1] for x in only)))
    seen = set()
    for x in other:
        name, f = x.split('/', 1)
        if f in seen:
            continue
        seen.add(f)
        r = subprocess.run(['diff', os.path.join(D, left, name, 'build', 'gen', f), os.path.join(D, right, name, 'build', 'gen', f)], capture_output=True, text=True)
        lines = [re.sub(r'\s+', ' ', l)[:110] for l in r.stdout.splitlines() if l.startswith(('<', '>'))]
        print(f'{f} ({name}) : {len(lines)} lignes changées', lines[:4])


compare('a', 'b', names, f'les {len(names)} exemples, par la {VA} puis par la {VB}')
if faces:
    compare('af', 'bf', [n + '_' + v for n, v in faces], f'{len(faces)} VI exécutés seuls (--face)')
