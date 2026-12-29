#!/usr/bin/env python3
"""Dessine l'icône de l'exemple DemoVueBureau : examples/DemoVueBureau/ihm/principale/favicon.ico.

    python3 tools/icone_exemple.py            # réécrit l'icône de l'exemple
    python3 tools/icone_exemple.py <fichier>  # l'écrit ailleurs

Un carré aux coins ronds, de l'encre de l'éditeur, traversé d'une courbe claire : rien qui soit le logo d'une marque.
Trois images de 16, 32 et 48 pixels, en bitmaps de 32 bits sans compression : le fichier est le même, à l'octet près,
quels que soient la machine et son Python — tests/test_vue_bureau.py le compare à ce que ce script dessine.
"""
import math
import os
import struct
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICONE = os.path.join(RACINE, "examples", "DemoVueBureau", "ihm", "principale", "favicon.ico")
COTES = (16, 32, 48)
FOND = (0x18, 0x22, 0x2E)       # l'encre du thème clair de l'éditeur (--ink)
TRAIT = (0xFF, 0xFF, 0xFF)
FIN = 4                         # chaque pixel est sondé en FIN × FIN points


def courbe():
    """La courbe, en fractions du côté : une période de sinusoïde, d'un bord à l'autre du carré."""
    points = []
    for k in range(49):
        t = k / 48
        points.append((0.17 + 0.66 * t, 0.5 - 0.2 * math.sin(2 * math.pi * t)))
    return points


def distance(px, py, ax, ay, bx, by):
    """D'un point à un segment."""
    dx, dy = bx - ax, by - ay
    longueur = dx * dx + dy * dy
    t = 0.0 if longueur == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / longueur))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def dans_le_carre(x, y, rayon=0.2):
    """Le point est-il dans le carré aux coins ronds, qui remplit l'image ?"""
    cx = min(max(x, rayon), 1 - rayon)
    cy = min(max(y, rayon), 1 - rayon)
    return math.hypot(x - cx, y - cy) <= rayon


def image(cote):
    """Les pixels de l'image de ce côté : une liste de lignes, de haut en bas, de (rouge, vert, bleu, opacité)."""
    points = courbe()
    demi = max(0.062, 0.95 / cote)          # la demi-épaisseur du trait : au moins deux pixels de large
    lignes = []
    for j in range(cote):
        ligne = []
        for i in range(cote):
            fond = trait = 0
            for sj in range(FIN):
                for si in range(FIN):
                    x, y = (i + (si + 0.5) / FIN) / cote, (j + (sj + 0.5) / FIN) / cote
                    if not dans_le_carre(x, y):
                        continue
                    fond += 1
                    if min(distance(x, y, *a, *b) for a, b in zip(points, points[1:])) <= demi:
                        trait += 1
            if fond == 0:
                ligne.append((0, 0, 0, 0))
                continue
            part = trait / fond
            ligne.append(tuple(int(round(f + (t - f) * part)) for f, t in zip(FOND, TRAIT)) + (int(round(255 * fond / (FIN * FIN))),))
        lignes.append(ligne)
    return lignes


def bitmap(lignes):
    """Une image d'icône : l'en-tête d'un bitmap de 32 bits (hauteur doublée), les lignes de bas en haut, puis le masque."""
    cote = len(lignes)
    pixels = b"".join(struct.pack("<4B", bleu, vert, rouge, opacite) for ligne in reversed(lignes) for rouge, vert, bleu, opacite in ligne)
    rang = ((cote + 31) // 32) * 4
    masque = b""
    for ligne in reversed(lignes):
        bits = bytearray(rang)
        for i, pixel in enumerate(ligne):
            if pixel[3] == 0:
                bits[i // 8] |= 0x80 >> (i % 8)
        masque += bytes(bits)
    return struct.pack("<IiiHHIIiiII", 40, cote, 2 * cote, 1, 32, 0, len(pixels) + len(masque), 0, 0, 0, 0) + pixels + masque


def icone():
    """Le fichier .ico : son en-tête, une entrée par image, puis les images."""
    images = [bitmap(image(cote)) for cote in COTES]
    tete = struct.pack("<HHH", 0, 1, len(images))
    place = len(tete) + 16 * len(images)
    entrees = b""
    for cote, octets in zip(COTES, images):
        entrees += struct.pack("<BBBBHHII", cote, cote, 0, 0, 1, 32, len(octets), place)
        place += len(octets)
    return tete + entrees + b"".join(images)


if __name__ == "__main__":
    cible = sys.argv[1] if len(sys.argv) > 1 else ICONE
    os.makedirs(os.path.dirname(os.path.abspath(cible)), exist_ok=True)
    with open(cible, "wb") as f:
        f.write(icone())
    print(f"{cible} : {os.path.getsize(cible)} octets, {len(COTES)} images ({', '.join(str(c) for c in COTES)} pixels)")
