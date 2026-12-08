"""Contrôles sur les sources de l'éditeur, sans navigateur.

    python3 -m pytest tests/test_sources.py
"""
import glob
import os
import re

from harness import ROOT


def test_aucune_methode_definie_deux_fois_dans_une_classe():
    """En JavaScript, une seconde méthode du même nom remplace la première sans un mot : celle que le
    reste de la classe appelait disparaît. C'est arrivé pendant la 0.8 (une annonce des fils perdus en
    a masqué une autre) ; ce test le voit avant le navigateur."""
    method = re.compile(r"^  (?:async |static |get |set )?([A-Za-z_$][\w$]*)\([^)]*\) \{$")
    for path in sorted(glob.glob(os.path.join(ROOT, "web", "js", "*.js"))):
        name = None
        seen = {}
        with open(path, encoding="utf-8") as f:
            for number, line in enumerate(f, 1):
                line = line.rstrip("\n")
                start = re.match(r"^(?:export )?class (\w+)", line)
                if start:
                    name, seen = start.group(1), {}
                    continue
                if name and line == "}":
                    name = None
                    continue
                m = method.match(line) if name else None
                if not m or m.group(1) in ("if", "for", "while", "switch", "catch"):
                    continue
                key = (line.split("(")[0].strip())          # « get x » et « set x » sont deux choses
                assert key not in seen, f"{os.path.basename(path)} : {name}.{m.group(1)} est définie ligne {seen[key]} et ligne {number}"
                seen[key] = number


def test_chaque_module_importe_ce_qu_il_emploie_des_autres():
    """Un nom importé d'un autre module doit y être exporté : une faute de frappe dans un import n'apparaît
    sinon qu'au chargement de la page."""
    exports = {}
    sources = {}
    for path in glob.glob(os.path.join(ROOT, "web", "js", "*.js")):
        text = open(path, encoding="utf-8").read()
        base = os.path.basename(path)
        sources[base] = text
        names = set(re.findall(r"^export (?:async )?(?:function\*?|const|let|class) ([A-Za-z_$][\w$]*)", text, re.M))
        for group in re.findall(r"^export \{([^}]*)\}", text, re.M):
            names.update(part.split(" as ")[-1].strip() for part in group.split(",") if part.strip())
        exports[base] = names
    for base, text in sources.items():
        for names, source in re.findall(r"^import \{([^}]*)\} from '\./([\w.]+)';", text, re.M | re.S):
            assert source in exports, f"{base} importe de {source}, qui n'existe pas"
            for part in names.split(","):
                wanted = part.strip().split(" as ")[0].strip()
                if wanted:
                    assert wanted in exports[source], f"{base} importe « {wanted} » de {source}, qui ne l'exporte pas"
