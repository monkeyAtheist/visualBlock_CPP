"""Ne recompiler que si quelque chose a changé (0.34.1) : « Exécuter », « Compiler », « filaire run » et
« filaire build » laissent une marque après une compilation réussie (build/compilation.json), l'empreinte
de tout ce que la compilation consomme. Tant que l'empreinte est la même et que l'exécutable existe, il
est lancé sans repasser par le compilateur.

Le compilateur est ici un g++ de façade, qui note chacun de ses appels avant de passer la main au vrai :
on compte les compilations, on ne les devine pas.

    python3 -m pytest tests/test_deja_compile.py
"""
import json
import os
import shutil
import stat
import subprocess
import time

import pytest

from harness import BINARY, DEV_ARGS, ROOT, Server
from test_code import code, diagnostics
from test_core import make_project, node, program_output, wire
from test_variables import const, show


def facade(tmp_path, machine=None, name="g++"):
    """Un g++ qui note ses appels dans journal.txt. machine : ce qu'il répond à -dumpmachine, à la place
    de la cible du vrai compilateur."""
    d = tmp_path / "facade"
    d.mkdir(exist_ok=True)
    journal = d / "journal.txt"
    journal.touch()
    script = d / name
    cible = f'if [ "$1" = -dumpmachine ]; then echo "{machine}"; exit 0; fi\n' if machine else ""
    script.write_text(f'#!/bin/sh\necho "$@" >> "{journal}"\n{cible}exec {shutil.which("g++")} "$@"\n', encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return str(script), journal


def compilations(journal):
    """Nombre de fois que le compilateur a produit un exécutable : ses éditions de liens. (Ses autres appels
    compilent un source vers son objet, depuis la 0.35, ou disent sa version et sa cible.)"""
    return sum(1 for line in journal.read_text(encoding="utf-8").splitlines() if " -o bin/" in f" {line} ")


def objets(journal):
    """Nombre de sources compilés, chacun vers son objet."""
    return sum(1 for line in journal.read_text(encoding="utf-8").splitlines() if " -c " in f" {line} ")


class Outil:
    """La ligne de commande de Filaire, avec le g++ de façade, et un cache du poste à lui : ce que « Débogage » a de commun à
    tous les projets s'y range."""

    def __init__(self, tmp_path, machine=None):
        self.gxx, self.journal = facade(tmp_path, machine)
        self.cache = str(tmp_path / "cache_du_poste")

    def __call__(self, *args, env=None):
        e = dict(os.environ, FILAIRE_GXX=self.gxx, FILAIRE_CACHE_TIERS=self.cache, **(env or {}))
        r = subprocess.run([BINARY, args[0], *DEV_ARGS, *args[1:]], capture_output=True, text=True, timeout=180, env=e, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout + r.stderr

    @property
    def compilations(self):
        return compilations(self.journal)

    @property
    def objets(self):
        return objets(self.journal)


def affiche(texte, x=40, y=40):
    """Un VI qui affiche un texte ; x, y : où est posée la constante."""
    return ([const("n1", "string", texte, x, y), node("n2", "console.print", 220, 40)], [wire(1, ("n1", "out"), ("n2", "x"))])


def marque(projet):
    with open(os.path.join(projet, "build", "compilation.json"), encoding="utf-8") as f:
        return json.load(f)


def test_le_second_lancement_ne_recompile_pas(tmp_path):
    """Le premier « run » compile ; le second lance l'exécutable tel qu'il est, et le dit."""
    outil = Outil(tmp_path)
    d = shutil.copytree(os.path.join(ROOT, "examples", "Demo"), tmp_path / "Demo")
    code_, out = outil("run", str(d))
    assert code_ == 0 and "Compilation avec g++" in out, out
    attendu = ["Moyenne = 9.75", "en dessous du seuil", "moyenne = 9.75"]
    assert program_output(out) == attendu
    assert outil.compilations == 1
    exe = d / "build" / "bin" / "Demo"
    date = exe.stat().st_mtime_ns
    m = marque(d)
    assert m["toolchain"].startswith("g++ ") and m["executable"] == "Demo" and len(m["fingerprint"]) == 32 and m["target"]
    assert len(m["executable_digest"]) == 32

    for _ in range(3):
        code_, out = outil("run", str(d))
        assert code_ == 0 and "Déjà compilé avec g++" in out and "Compilation avec" not in out, out
        assert program_output(out) == attendu
    assert outil.compilations == 1 and exe.stat().st_mtime_ns == date
    assert marque(d) == m

    # « build » de même : rien à refaire, et la ligne « Exécutable » reste.
    code_, out = outil("build", str(d))
    assert code_ == 0 and "Déjà compilé" in out and out.rstrip().splitlines()[-1].startswith("Exécutable : "), out
    assert outil.compilations == 1


def test_ce_qui_fait_recompiler(tmp_path):
    """Le diagramme, le mode Débogage, l'exécutable disparu, --rebuild : chacun fait recompiler une fois, puis
    plus rien tant que rien ne change."""
    outil = Outil(tmp_path)
    d = make_project(str(tmp_path), {"Main": affiche("un")})

    def lance(*options, attendu, compile_):
        avant = outil.compilations
        code_, out = outil("run", d, *options)
        assert code_ == 0 and program_output(out) == [attendu], out
        assert outil.compilations - avant == (1 if compile_ else 0), out
        assert ("Compilation avec" in out) == compile_ and ("Déjà compilé" in out) == (not compile_)

    lance(attendu="un", compile_=True)
    lance(attendu="un", compile_=False)

    # Le diagramme change : une constante.
    make_project(str(tmp_path), {"Main": affiche("deux")})
    lance(attendu="deux", compile_=True)
    lance(attendu="deux", compile_=False)

    # Le VI réécrit tel quel (une date de fichier nouvelle, le même contenu) ne fait rien recompiler.
    make_project(str(tmp_path), {"Main": affiche("deux")})
    lance(attendu="deux", compile_=False)

    # Un bloc déplacé ne change pas le programme : le code généré est le même, rien n'est recompilé.
    make_project(str(tmp_path), {"Main": affiche("deux", x=70, y=110)})
    lance(attendu="deux", compile_=False)

    # Le mode Débogage est une autre compilation ; y revenir aussi.
    lance("--debug", attendu="deux", compile_=True)
    lance("--debug", attendu="deux", compile_=False)
    lance(attendu="deux", compile_=True)
    lance(attendu="deux", compile_=False)

    # L'exécutable a disparu.
    os.remove(os.path.join(d, "build", "bin", "P"))
    lance(attendu="deux", compile_=True)
    lance(attendu="deux", compile_=False)

    # L'exécutable n'est plus celui que la compilation a produit (celui d'une autre machine, arrivé par un
    # dossier synchronisé) : il n'est pas lancé à sa place.
    shutil.copy(shutil.which("true"), os.path.join(d, "build", "bin", "P"))
    lance(attendu="deux", compile_=True)
    lance(attendu="deux", compile_=False)

    # La marque a disparu, ou n'est plus lisible.
    os.remove(os.path.join(d, "build", "compilation.json"))
    lance(attendu="deux", compile_=True)
    with open(os.path.join(d, "build", "compilation.json"), "w", encoding="utf-8") as f:
        f.write("{ ceci n'est pas du JSON")
    lance(attendu="deux", compile_=True)
    lance(attendu="deux", compile_=False)

    # --rebuild : quand même.
    lance("--rebuild", attendu="deux", compile_=True)
    lance(attendu="deux", compile_=False)


def test_blocs_cpp_du_projet(tmp_path):
    """Les blocs C++ du projet font partie de ce que la compilation lit : un .cpp, un .h, un fichier de plus."""
    outil = Outil(tmp_path)
    d = shutil.copytree(os.path.join(ROOT, "examples", "DemoBlocsCpp"), tmp_path / "DemoBlocsCpp")

    def lance(compile_):
        avant = outil.compilations
        code_, out = outil("run", str(d))
        assert code_ == 0, out
        assert outil.compilations - avant == (1 if compile_ else 0), out
        return program_output(out)

    sortie = lance(True)
    assert lance(False) == sortie

    source = d / "blocs" / "geometrie.cpp"
    source.write_text(source.read_text(encoding="utf-8") + "\n// une remarque de plus\n", encoding="utf-8")
    assert lance(True) == sortie
    assert lance(False) == sortie

    entete = d / "blocs" / "geometrie.h"
    entete.write_text(entete.read_text(encoding="utf-8") + "\n// une remarque de plus\n", encoding="utf-8")
    assert lance(True) == sortie
    assert lance(False) == sortie

    # Un en-tête rangé dans un sous-dossier compte aussi.
    (d / "blocs" / "communs").mkdir()
    (d / "blocs" / "communs" / "reglages.h").write_text("#pragma once\n", encoding="utf-8")
    assert lance(True) == sortie
    assert lance(False) == sortie


def test_une_compilation_ratee_ne_laisse_pas_de_marque(tmp_path):
    """Une compilation qui échoue retire la marque de la précédente : rien ne passe pour « déjà compilé »
    tant qu'une compilation n'a pas réussi de nouveau."""
    outil = Outil(tmp_path)

    def projet(texte):
        return make_project(str(tmp_path), {"Main": (
            [code("n1", 40, 40, texte, outputs=[("y", "y", "i32")]), show("n2", 400, 40)],
            [wire(1, ("n1", "y"), ("n2", "x"))])})

    d = projet("y = 7;")
    code_, out = outil("run", d)
    assert code_ == 0 and program_output(out) == ["7"], out
    assert os.path.exists(os.path.join(d, "build", "compilation.json"))

    projet("y = pas_declaree;")
    code_, out = outil("run", d)
    assert code_ == 1 and "Échec de la compilation" in out and diagnostics(out), out
    assert not os.path.exists(os.path.join(d, "build", "compilation.json"))
    # Relancé tel quel, il recompile le source fautif et échoue de même : l'ancien exécutable n'est pas lancé
    # à sa place, et l'édition de liens n'est pas tentée.
    avant, objets_avant = outil.compilations, outil.objets
    code_, out = outil("run", d)
    assert code_ == 1 and "Déjà compilé" not in out and outil.objets == objets_avant + 1 and outil.compilations == avant, out

    # Revenu au texte d'avant : une compilation, puis plus rien.
    projet("y = 7;")
    code_, out = outil("run", d)
    assert code_ == 0 and "Compilation avec" in out and program_output(out) == ["7"], out
    avant = outil.compilations
    code_, out = outil("run", d)
    assert code_ == 0 and "Déjà compilé" in out and outil.compilations == avant, out


def test_les_avertissements_restent(tmp_path):
    """Ce que le compilateur avait dit en compilant (un avertissement) est rendu à son bloc de la même façon
    quand on ne recompile pas."""
    outil = Outil(tmp_path)
    d = make_project(str(tmp_path), {"Main": (
        [code("n1", 40, 40, "#warning à revoir\ny = 3;", outputs=[("y", "y", "i32")]), show("n2", 400, 40)],
        [wire(1, ("n1", "y"), ("n2", "x"))])})
    code_, out = outil("run", d)
    assert code_ == 0 and program_output(out) == ["3"], out
    premiers = diagnostics(out, "avertissement de compilation")
    assert len(premiers) == 1 and "revoir" in premiers[0][1] and "n1" in premiers[0][0], out
    assert "revoir" in marque(d)["output"]

    code_, out = outil("run", d)
    assert code_ == 0 and "Déjà compilé" in out and program_output(out) == ["3"], out
    assert diagnostics(out, "avertissement de compilation") == premiers
    assert outil.compilations == 1


def test_le_compilateur_et_sa_cible(tmp_path):
    """Un dossier de projet partagé entre deux machines : le même chemin de compilateur, la même version, mais
    une autre cible (un PC ARM et un PC Intel). L'exécutable de l'une n'est pas celui de l'autre : il est
    recompilé. Un autre compilateur de même."""
    d = make_project(str(tmp_path), {"Main": affiche("ici")})
    intel = Outil(tmp_path, machine="x86_64-w64-mingw32")
    code_, out = intel("run", d)
    assert code_ == 0 and program_output(out) == ["ici"], out
    assert marque(d)["target"] == "x86_64-w64-mingw32"
    code_, out = intel("run", d)
    assert "Déjà compilé" in out and intel.compilations == 1

    arm = Outil(tmp_path, machine="aarch64-w64-mingw32")   # la même façade, réécrite : le même chemin
    assert arm.gxx == intel.gxx
    code_, out = arm("run", d)
    assert code_ == 0 and "Compilation avec" in out and program_output(out) == ["ici"], out
    assert marque(d)["target"] == "aarch64-w64-mingw32" and arm.compilations == 2
    code_, out = arm("run", d)
    assert "Déjà compilé" in out and arm.compilations == 2

    code_, out = arm("toolchains")
    assert "Cible : aarch64-w64-mingw32" in out, out

    if shutil.which("clang++"):
        code_, out = arm("run", d, "--toolchain", "clang")
        assert code_ == 0 and "Compilation avec clang++" in out and program_output(out) == ["ici"], out
        code_, out = arm("run", d, "--toolchain", "clang")
        assert "Déjà compilé avec clang++" in out, out
        code_, out = arm("run", d)   # de retour à g++ : l'exécutable est celui de clang++
        assert "Compilation avec g++" in out and arm.compilations == 3, out


def test_dans_l_editeur(tmp_path):
    """L'API de l'éditeur : « Exécuter » deux fois de suite ne compile qu'une fois ; force recompile ; « Compiler »
    sur un projet à jour le dit, et dit comment recompiler quand même."""
    with Server() as srv:
        def tache(**params):
            code_, res = srv.post("/api/build", dict({"project": "Demo"}, **params))
            assert code_ == 200 and res["ok"], res
            st, entries = srv.wait_job(timeout=120)
            return st, entries

        def textes(entries, nature):
            return [e["t"] for e in entries if e["k"] == nature]

        st, entries = tache(run=True)
        assert st["ok"] and textes(entries, "cmd") and any("Compilation réussie" in t for t in textes(entries, "ok"))
        sortie = "".join(textes(entries, "out"))
        assert "Moyenne = 9.75" in sortie

        st, entries = tache(run=True)
        assert st["ok"] and not textes(entries, "cmd"), entries
        assert any(t.startswith("Déjà compilé, rien n'a changé depuis : ") for t in textes(entries, "ok"))
        assert "".join(textes(entries, "out")) == sortie
        assert st["compiled"] is True

        st, entries = tache(run=False)
        assert st["ok"] and not textes(entries, "cmd")
        assert any("en tenant Maj" in t for t in textes(entries, "info"))

        st, entries = tache(run=False, force=True)
        assert st["ok"] and textes(entries, "cmd") and any("Compilation réussie" in t for t in textes(entries, "ok"))

        # Le mode Débogage : une autre compilation.
        st, entries = tache(run=True, debug=True)
        assert st["ok"] and textes(entries, "cmd")
        st, entries = tache(run=True, debug=True)
        assert st["ok"] and not textes(entries, "cmd")

        # Les compilateurs disent leur cible.
        _, state = srv.get("/api/state")
        assert all(t.get("target") for t in state["toolchains"]), state["toolchains"]
