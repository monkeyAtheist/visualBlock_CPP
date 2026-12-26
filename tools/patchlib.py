"""Remplacements exacts et comptés dans les fichiers du projet.

Un script de modification écrit ce qu'il attend de trouver, et ce qu'il met à la place ; si l'ancien texte n'est pas là
exactement le nombre de fois annoncé (une, d'office), rien n'est écrit et le script s'arrête. C'est ainsi que se modifient
les gros fichiers d'une ligne par paragraphe (README.md, docs/architecture.md) et le catalogue des blocs
(resources/core.blocks.json, qu'on ne réécrit jamais par json.dump : sa mise en page est faite à la main).

    import sys; sys.path.insert(0, 'tools')
    from patchlib import File
    f = File('src/util.cpp')
    f.rep('const char* const kVersion = "0.62.0";', 'const char* const kVersion = "0.63.0";')
    f.save()

L'arbre modifié est la racine du dépôt, ou celui que dit PATCH_ROOT (une copie figée, par exemple).
"""
import io
import os

ROOT = os.environ.get('PATCH_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if not ROOT.endswith(os.sep):
    ROOT += os.sep


class File:
    def __init__(self, rel):
        self.rel = rel
        self.path = os.path.join(ROOT, rel)
        self.s = io.open(self.path, encoding='utf-8', newline='').read()
        self.n = 0

    def rep(self, old, new, count=1):
        """Remplace old par new ; old doit être présent exactement count fois, et new doit en différer."""
        assert old != new, (self.rel, 'ancien et nouveau textes identiques', old[:120])
        c = self.s.count(old)
        assert c == count, (self.rel, c, old[:120])
        self.s = self.s.replace(old, new)
        self.n += 1

    def after(self, anchor, text):
        self.rep(anchor, anchor + text)

    def before(self, anchor, text):
        self.rep(anchor, text + anchor)

    def save(self):
        io.open(self.path, 'w', encoding='utf-8', newline='').write(self.s)
        print(self.rel, ':', self.n, 'remplacements')
