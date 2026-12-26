#!/usr/bin/env python3
"""Compile pour Windows (MinGW-w64 croisé) le programme généré dans <projet>/build/gen, comme le ferait l'outil sous Windows :
chaque .cpp en objet, puis l'édition de liens (-static, -mwindows pour un programme à IHM, les bibliothèques de Windows que
ses fichiers demandent). Rend le chemin de l'exécutable.

    wincross.py <dossier du projet> <nom de l'exe> [--O0]
"""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

GXX = "x86_64-w64-mingw32-g++"


def cross(projet, exe, opt="-O1", jobs=2, flags=()):
    gen = os.path.join(projet, "build", "gen")
    out = os.path.join(projet, "build", "win")
    os.makedirs(os.path.join(out, "obj"), exist_ok=True)
    os.makedirs(os.path.join(projet, "build", "bin"), exist_ok=True)
    sources = sorted(f for f in os.listdir(gen) if f.endswith(".cpp"))
    # Les blocs C++ du projet (son dossier « blocs ») : ses en-têtes, et ses sources compilées avec le reste.
    blocs = os.path.join(projet, "blocs")
    siens = sorted(f for f in os.listdir(blocs) if f.endswith(".cpp")) if os.path.isdir(blocs) else []
    if os.path.isdir(blocs):
        flags = (*flags, "-I", blocs)
    # Un seul point d'entrée : celui du programme demandé (main.cpp, ou face_<VI>_main.cpp).
    mains = [f for f in sources if f == "main.cpp" or f.endswith("_main.cpp")]
    garde = "main.cpp" if not exe.startswith("face_") else exe + "_main.cpp"
    sources = [f for f in sources if f not in mains or f == garde]

    def un(src):
        sien = src.startswith("blocs/")
        obj = os.path.join(out, "obj", ("blocs_" if sien else "") + os.path.basename(src)[:-4] + ".o")
        chemin = os.path.join(projet, src) if sien else os.path.join(gen, src)
        r = subprocess.run([GXX, "-std=c++17", "-fwrapv", opt, "-Wall", "-Wextra", *flags, "-I", gen, "-c", chemin, "-o", obj], capture_output=True, text=True)
        return src, obj, r.returncode, r.stderr

    sources += ["blocs/" + f for f in siens]

    objs, erreurs, avertis = [], [], []
    with ThreadPoolExecutor(jobs) as pool:
        for src, obj, code, err in pool.map(un, sources):
            objs.append(obj)
            if code != 0:
                erreurs.append((src, err[:3000]))
            elif err.strip():
                avertis.append((src, err[:1500]))
    if erreurs:
        raise SystemExit("erreurs de compilation : " + repr(erreurs)[:6000])
    texte = lambda f: open(os.path.join(gen, f), encoding="utf-8", errors="replace").read()
    a = set(os.listdir(gen))
    libs = []
    if a & {"link_transport.cpp", "instrument_transport.cpp"}: libs += ["-lws2_32"]
    if "web_transport.cpp" in a: libs += ["-lwinhttp"]
    if "system_transport.cpp" in a: libs += ["-luser32", "-ladvapi32"]
    if "image_transport.cpp" in a: libs += ["-lgdi32", "-luser32", "-lshell32"]
    gui = garde == "main.cpp" and "flrt::panel_window(" in texte("main.cpp")
    cible = os.path.join(projet, "build", "bin", exe + ".exe")
    r = subprocess.run([GXX, "-static", *(["-mwindows"] if gui else []), "-o", cible, *objs, *libs], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("erreur d'édition de liens : " + r.stderr[:5000])
    return cible, avertis, gui


if __name__ == "__main__":
    cible, avertis, gui = cross(sys.argv[1], sys.argv[2], opt="-O0" if "--O0" in sys.argv else "-O1")
    print(cible, "(IHM, sans console)" if gui else "", "; avertissements :", len(avertis))
    for src, err in avertis[:6]:
        print("  ", src, ":", err[:400].replace("\n", " | "))
