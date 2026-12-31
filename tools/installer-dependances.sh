#!/bin/bash
# Installe ce qu'il faut pour compiler Filaire et jouer ses essais sous Ubuntu ou Debian : WSL, une machine Linux, ou le
# script de préparation d'une session cloud de Claude Code. À lancer en administrateur (sudo), depuis la racine du dépôt.
#
#   tools/installer-dependances.sh               le nécessaire, et ce qui est facultatif
#   tools/installer-dependances.sh --windows     en plus : MinGW-w64 et Wine, 64 et 32 bits (tests/test_windows.py, tools/windows/)
#   tools/installer-dependances.sh --verifier    n'installe rien : dit ce que la machine a, et ce qui lui manque
#
# Ce que les essais demandent :
#   - nécessaire : g++, clang++, cmake, python3 avec pytest et playwright, un Chromium pour Playwright, node et eslint ;
#   - facultatif, les essais concernés sont sautés sans eux : numpy, scipy, Pillow, OpenCV (calcul, signal, image, son,
#     vidéo, Wi-Fi) ; FFmpeg ; D-Bus (Bluetooth) ; xvfb, openbox, xdotool et xprop (la fenêtre d'un programme à l'écran) ;
#     MinGW-w64 et Wine (les branches Windows exécutées) ; g++-multilib (un projet en 32 bits) ; SDL3 compilée pour ce poste (la fenêtre de bureau d'une vue :
#     tools/construire-sdl.sh la construit, sans sudo, une fois les en-têtes de X11 installés ici).
# Là où Playwright ne peut pas télécharger son Chromium mais où un Chrome est installé (une session cloud) :
#   export FILAIRE_CHROMIUM=/chemin/de/chrome      les essais le prennent (tests/harness.py)
# Chaque étape dit si elle a réussi ; une étape manquée n'arrête pas les suivantes. N'a été exécuté, à ce jour, que par
# morceaux sur la machine où Filaire a été écrit (Ubuntu 24.04) : relisez ce qu'il affiche.
set -u
MODE="${1:-}"

a() { command -v "$1" > /dev/null 2>&1; }
module() { python3 -c "import $1" > /dev/null 2>&1; }

bilan() {
  echo "--- ce que la machine a"
  for outil in g++ clang++ cmake python3 node eslint; do
    if a "$outil"; then echo "  $outil : $("$outil" --version 2>&1 | head -1)"; else echo "  $outil : ABSENT (nécessaire)"; fi
  done
  for outil in zip unzip; do
    if a "$outil"; then echo "  $outil : présent"; else echo "  $outil : ABSENT (nécessaire pour empaqueter une version)"; fi
  done
  for m in pytest playwright; do
    if module "$m"; then echo "  python : $m présent"; else echo "  python : $m ABSENT (nécessaire)"; fi
  done
  if [ -n "${FILAIRE_CHROMIUM:-}" ]; then
    if [ -x "$FILAIRE_CHROMIUM" ]; then echo "  Chromium des essais : $FILAIRE_CHROMIUM (FILAIRE_CHROMIUM)"; else echo "  FILAIRE_CHROMIUM désigne $FILAIRE_CHROMIUM, qui n'existe pas"; fi
  else
    chemin="$(python3 -c 'from playwright.sync_api import sync_playwright
with sync_playwright() as p: print(p.chromium.executable_path)' 2> /dev/null)"
    if [ -n "$chemin" ] && [ -x "$chemin" ]; then echo "  Chromium de Playwright : présent"; else echo "  Chromium de Playwright : ABSENT (python3 -m playwright install chromium, ou FILAIRE_CHROMIUM)"; fi
  fi
  for m in numpy scipy PIL cv2; do
    if module "$m"; then echo "  python : $m présent"; else echo "  python : $m absent (facultatif : des essais seront sautés)"; fi
  done
  for outil in ffmpeg ffprobe openssl dbus-daemon busctl xvfb-run openbox xdotool xprop x86_64-w64-mingw32-g++ i686-w64-mingw32-g++; do
    if a "$outil"; then echo "  $outil : présent"; else echo "  $outil : absent (facultatif)"; fi
  done
  # Debian et Ubuntu rangent wine64 hors du PATH.
  if a wine64 || [ -x /usr/lib/wine/wine64 ]; then echo "  wine64 : présent"; else echo "  wine64 : absent (facultatif)"; fi
  if [ -x /usr/lib/wine/wine ]; then echo "  wine32 : présent"; else echo "  wine32 : absent (facultatif)"; fi
  # g++ -m32 est accepté sans elles : c'est la bibliothèque du C++ en 32 bits qui dit si g++-multilib est là.
  if a g++ && [ -e "$(dirname "$(g++ -print-file-name=libstdc++.a)")/32/libstdc++.a" ]; then echo "  g++-multilib : présent"; else echo "  g++-multilib : absent (facultatif)"; fi
  # SDL3, pour la fenêtre de bureau : dans le cache de qui lance les essais — pas de l'administrateur.
  bash "$(dirname "$0")/construire-sdl.sh" --verifier | sed -e 's/^/  /' -e 's/ABSENTE/absente (facultatif)/'
}

if [ "$MODE" = "--verifier" ]; then bilan; exit 0; fi

etape() { echo "--- $1"; shift; if "$@"; then echo "    fait"; else echo "    ÉCHEC : $*"; fi; }
export DEBIAN_FRONTEND=noninteractive
etape "liste des paquets" apt-get update -q
etape "compilateurs et outils" apt-get install -y -q g++ clang cmake make python3 python3-pip nodejs npm zip unzip
etape "facultatif : écran virtuel, FFmpeg, D-Bus, OpenSSL" apt-get install -y -q xvfb openbox xdotool x11-utils ffmpeg dbus openssl
etape "facultatif : les en-têtes de X11, pour construire SDL3 (tools/construire-sdl.sh)" apt-get install -y -q curl libx11-dev libxext-dev libxrandr-dev libxcursor-dev libxfixes-dev libxi-dev libxss-dev libxtst-dev libxkbcommon-dev
[ "$(uname -m)" = x86_64 ] && etape "facultatif : les programmes 32 bits" apt-get install -y -q g++-multilib
if [ "$MODE" = "--windows" ]; then
  etape "MinGW-w64 et Wine" apt-get install -y -q g++-mingw-w64-x86-64-posix wine64
  etape "MinGW-w64, 32 bits" apt-get install -y -q g++-mingw-w64-i686-posix
  etape "Wine, 32 bits" sh -c "dpkg --add-architecture i386 && apt-get update -q && apt-get install -y -q wine32:i386"
fi
# pip refuse d'écrire dans le Python du système depuis Ubuntu 23.04 (PEP 668) : on le lui demande explicitement.
PIP="python3 -m pip install -q"
python3 -m pip install --help 2> /dev/null | grep -q -- "--break-system-packages" && PIP="$PIP --break-system-packages"
etape "pytest et Playwright" $PIP pytest playwright
etape "facultatif : numpy, scipy, Pillow, OpenCV" $PIP numpy scipy pillow opencv-python-headless
if [ -z "${FILAIRE_CHROMIUM:-}" ]; then
  etape "le Chromium de Playwright" python3 -m playwright install --with-deps chromium
fi
a eslint || etape "ESLint" npm install -g eslint
bilan
