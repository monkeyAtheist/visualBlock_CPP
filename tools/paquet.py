"""L'archive d'une version vérifiée : les fichiers de l'arbre figé, et rien d'autre.

    python3 tools/paquet.py <dossier figé> <archive.zip> [<arbre de la version précédente>]

<dossier figé> est celui de tools/figer.sh (il contient filaire/ et files.txt), après la vérification. L'archive contient
un dossier filaire/ ; elle est relue (extraite à côté et comparée fichier par fichier) avant que le script rende la main.
Affiche le nombre de fichiers, la taille et le SHA-256 de l'archive, l'empreinte de l'arbre (le SHA-256 de la liste des
SHA-256 de ses fichiers, triés par nom), et, si l'arbre de la version précédente est donné, ce qui est nouveau, modifié ou
disparu. Écrit le tout dans <archive>.json. N'écrase rien : l'archive et les dossiers de travail ne doivent pas exister.

L'archive est écrite par Python, pas par la commande zip : celle d'Ubuntu n'y dit pas que les noms sont en UTF-8, et un
Windows français les lit alors en CP850 (« écrire » devient « ├®crire »).
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile

REL, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
OLD = os.path.abspath(sys.argv[3]) if len(sys.argv) > 3 else None
PKG = OUT + '.paquet'
CHECK = OUT + '.relu'
for chemin in (OUT, PKG, CHECK):
    assert not os.path.exists(chemin), f"{chemin} existe déjà : choisir un autre nom, ou le retirer d'abord"
files = [l.strip() for l in open(os.path.join(REL, 'files.txt'), encoding='utf-8') if l.strip()]
for f in files:
    dst = os.path.join(PKG, 'filaire', f)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(os.path.join(REL, 'filaire', f), dst)


def digest(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


os.makedirs(os.path.dirname(OUT), exist_ok=True)
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in files:
        z.write(os.path.join(PKG, 'filaire', f), os.path.normpath(os.path.join('filaire', f)))
with zipfile.ZipFile(OUT) as z:
    # Le bit 11 : « ce nom est en UTF-8 ». Sans lui, Windows abîme les noms accentués en extrayant.
    sans = [i.filename for i in z.infolist() if not i.filename.isascii() and not i.flag_bits & 0x800]
    assert not sans, f"noms accentués que l'archive ne dit pas en UTF-8 : {sans}"
    z.extractall(CHECK)
subprocess.run(['diff', '-r', os.path.join(PKG, 'filaire'), os.path.join(CHECK, 'filaire')], check=True)
relus = sorted('./' + os.path.relpath(os.path.join(r, n), os.path.join(CHECK, 'filaire')) for r, _, ns in os.walk(os.path.join(CHECK, 'filaire')) for n in ns)
assert relus == sorted(files), "l'archive relue n'a pas les fichiers de l'arbre figé"
tree = hashlib.sha256(''.join(f"{digest(os.path.join(CHECK, 'filaire', f))}  {f}\n" for f in sorted(files, key=lambda s: s.encode('utf-8'))).encode('utf-8')).hexdigest()
info = {'files': len(files), 'tree': tree, 'zip_bytes': os.path.getsize(OUT), 'zip_sha256': digest(OUT)}
if OLD:
    old = set()
    for root, _, names in os.walk(OLD):
        for n in names:
            old.add('./' + os.path.relpath(os.path.join(root, n), OLD))
    info['new'] = sorted(f for f in files if f not in old)
    info['changed'] = sorted(f for f in files if f in old and digest(os.path.join(PKG, 'filaire', f)) != digest(os.path.join(OLD, f)))
    info['gone'] = sorted(old - set(files))
json.dump(info, open(OUT + '.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in info.items()}, ensure_ascii=False))
if OLD:
    print('nouveaux :', info['new'])
    print('modifiés :', len(info['changed']))
    print('disparus :', info['gone'])
print('paquet :', PKG, '; relu dans :', CHECK)
