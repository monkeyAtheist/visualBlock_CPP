#!/bin/bash
# Construit SDL3 en bibliothèque statique pour la fenêtre de bureau d'une vue (tiers/LISEZ-MOI.md), réduite à ce qu'une IHM
# demande : la fenêtre, les événements, le rendu 2D, le presse-papiers. Ni son, ni manettes, ni capteurs, ni caméra, ni GPU.
#
#   tools/construire-sdl.sh              pour ce poste (Linux) : dans le cache du poste, où l'outil la cherche —
#                                        ~/.cache/filaire/tiers/sdl3/linux-<architecture>/libSDL3.a (FILAIRE_CACHE_TIERS le
#                                        déplace). Les essais de la fenêtre de bureau la demandent.
#   tools/construire-sdl.sh --mingw      pour Windows, avec le MinGW-w64 croisé : refait celle que le dépôt livre,
#                                        tiers/sdl3/mingw-x86_64/libSDL3.a, et ses en-têtes (tiers/sdl3/include). Sans la
#                                        bibliothèque C (SDL_LIBC=OFF) : elle se lie avec msvcrt comme avec UCRT.
#   tools/construire-sdl.sh --verifier   ne construit rien : dit ce que le poste a.
#
# Les sources : l'archive SDL3-<version>.tar.gz des versions de SDL (github.com/libsdl-org/SDL/releases), dont l'empreinte
# est vérifiée. FILAIRE_SDL_ARCHIVE nomme une archive déjà sur le poste (sans réseau) ; sinon elle est téléchargée.
# Changer de version : le numéro et l'empreinte ci-dessous, tiers/NOTICE.txt, tiers/LISEZ-MOI.md, puis « --mingw ».
#
# Il faut cmake ; pour Linux, les en-têtes de X11 (SDL charge ses bibliothèques à l'exécution) :
#   apt-get install libx11-dev libxext-dev libxrandr-dev libxcursor-dev libxfixes-dev libxi-dev libxss-dev libxtst-dev libxkbcommon-dev
# et pour « --mingw », x86_64-w64-mingw32-gcc (apt-get install g++-mingw-w64-x86-64-posix). Deux minutes sur quatre cœurs.
# Le dossier de travail : FILAIRE_BUILD_SDL (/tmp/filaire-sdl d'office).
set -u
. "$(dirname "$0")/commun.sh"
VERSION="3.4.22"
EMPREINTE="60311d7eb782ba4db8dcf29c01c25e04071973a464a31dd96016dcdbe3ec9427"
ADRESSE="https://github.com/libsdl-org/SDL/releases/download/release-$VERSION/SDL3-$VERSION.tar.gz"
B="${FILAIRE_BUILD_SDL:-/tmp/filaire-sdl}"
MODE="${1:-}"

ARCH="$(uname -m)"
[ "$ARCH" = "arm64" ] && ARCH="aarch64"
[ "$ARCH" = "amd64" ] && ARCH="x86_64"
CACHE="${FILAIRE_CACHE_TIERS:-${XDG_CACHE_HOME:-$HOME/.cache}/filaire/tiers}"
POSTE="$CACHE/sdl3/linux-$ARCH/libSDL3.a"
LIVREE="$RACINE/tiers/sdl3/mingw-x86_64/libSDL3.a"

if [ "$MODE" = "--verifier" ]; then
  if [ -f "$POSTE" ]; then echo "SDL3 de ce poste : $POSTE ($(wc -c < "$POSTE") octets)"; else echo "SDL3 de ce poste : ABSENTE ($POSTE) — tools/construire-sdl.sh la construit"; fi
  if [ -f "$LIVREE" ]; then echo "SDL3 livrée pour MinGW-w64 : $LIVREE ($(wc -c < "$LIVREE") octets)"; else echo "SDL3 livrée pour MinGW-w64 : ABSENTE ($LIVREE)"; fi
  exit 0
fi
if [ -n "$MODE" ] && [ "$MODE" != "--mingw" ]; then
  echo "tools/construire-sdl.sh : option inconnue, « $MODE » (--mingw, --verifier, ou rien)" >&2; exit 2
fi
command -v cmake > /dev/null 2>&1 || { echo "cmake est absent : apt-get install cmake" >&2; exit 1; }

# Les sources : l'archive, vérifiée, puis dépliée.
mkdir -p "$B" || exit 1
ARCHIVE="${FILAIRE_SDL_ARCHIVE:-$B/SDL3-$VERSION.tar.gz}"
if [ ! -f "$ARCHIVE" ]; then
  if [ -n "${FILAIRE_SDL_ARCHIVE:-}" ]; then echo "FILAIRE_SDL_ARCHIVE nomme $ARCHIVE, qui n'existe pas" >&2; exit 1; fi
  echo "téléchargement de $ADRESSE"
  if ! curl -fsSL --retry 3 -o "$ARCHIVE.partiel" "$ADRESSE"; then
    rm -f "$ARCHIVE.partiel"
    echo "téléchargement : échec. Posez l'archive sur le poste et nommez-la dans FILAIRE_SDL_ARCHIVE." >&2; exit 1
  fi
  mv "$ARCHIVE.partiel" "$ARCHIVE"
fi
LUE="$(sha256sum "$ARCHIVE" | cut -d' ' -f1)"
if [ "$LUE" != "$EMPREINTE" ]; then
  echo "$ARCHIVE n'est pas SDL3 $VERSION : son empreinte est $LUE, et l'on attend $EMPREINTE" >&2; exit 1
fi
SRC="$B/SDL3-$VERSION"
if [ ! -f "$SRC/CMakeLists.txt" ]; then
  tar -xzf "$ARCHIVE" -C "$B" || { echo "l'archive ne se déplie pas" >&2; exit 1; }
fi

COMMUN="-DCMAKE_BUILD_TYPE=Release -DSDL_SHARED=OFF -DSDL_STATIC=ON -DSDL_TEST_LIBRARY=OFF -DSDL_TESTS=OFF -DSDL_EXAMPLES=OFF"
REDUIT="-DSDL_AUDIO=OFF -DSDL_JOYSTICK=OFF -DSDL_HAPTIC=OFF -DSDL_HIDAPI=OFF -DSDL_SENSOR=OFF -DSDL_CAMERA=OFF -DSDL_POWER=OFF -DSDL_GPU=OFF -DSDL_TRAY=OFF -DSDL_OPENGLES=OFF -DSDL_VULKAN=OFF"
construit() {   # construit <dossier> <options de CMake…> : la bibliothèque est alors <dossier>/libSDL3.a
  local dossier="$1"; shift
  mkdir -p "$dossier"
  # shellcheck disable=SC2086
  if ! cmake -S "$SRC" -B "$dossier" $COMMUN $REDUIT "$@" > "$dossier/cmake.log" 2>&1; then
    tail -30 "$dossier/cmake.log"; echo "CMake : échec (journal : $dossier/cmake.log)" >&2; exit 1
  fi
  if ! cmake --build "$dossier" -j"$(nproc 2> /dev/null || echo 2)" > "$dossier/build.log" 2>&1; then
    grep -E "error|Error" -A3 "$dossier/build.log" | head -40; echo "compilation : échec (journal : $dossier/build.log)" >&2; exit 1
  fi
  [ -f "$dossier/libSDL3.a" ] || { echo "la compilation n'a pas donné $dossier/libSDL3.a" >&2; exit 1; }
}

if [ "$MODE" = "--mingw" ]; then
  command -v x86_64-w64-mingw32-gcc > /dev/null 2>&1 || { echo "x86_64-w64-mingw32-gcc est absent : apt-get install g++-mingw-w64-x86-64-posix" >&2; exit 1; }
  construit "$B/mingw-x86_64" -DSDL_LIBC=OFF -DSDL_OPENGL=OFF -DSDL_RENDER_D3D12=OFF -DCMAKE_TOOLCHAIN_FILE="$SRC/build-scripts/cmake-toolchain-mingw64-x86_64.cmake"
  mkdir -p "$(dirname "$LIVREE")" "$RACINE/tiers/sdl3/include/SDL3" || exit 1
  cp "$B/mingw-x86_64/libSDL3.a" "$LIVREE" || exit 1
  # Les en-têtes de la même version, et rien de ceux d'avant : ceux de l'archive, sans ceux des essais de SDL ni ceux
  # d'OpenGL, d'EGL et de Vulkan, qu'aucun autre n'inclut ; SDL_revision.h est celui que la compilation a écrit.
  find "$RACINE/tiers/sdl3/include/SDL3" -maxdepth 1 -name "*.h" -delete
  for entete in "$SRC"/include/SDL3/*.h; do
    case "$(basename "$entete")" in
      SDL_test*.h | SDL_opengl*.h | SDL_egl.h | SDL_vulkan.h | SDL_revision.h) ;;
      *) cp "$entete" "$RACINE/tiers/sdl3/include/SDL3/" || exit 1 ;;
    esac
  done
  cp "$B/mingw-x86_64/include-revision/SDL3/SDL_revision.h" "$RACINE/tiers/sdl3/include/SDL3/" || exit 1
  cp "$SRC/LICENSE.txt" "$RACINE/tiers/sdl3/LICENSE.txt" || exit 1
  echo "SDL3 $VERSION pour MinGW-w64 : $LIVREE ($(wc -c < "$LIVREE") octets), et ses en-têtes"
  exit 0
fi

if [ "$(uname -s)" != "Linux" ]; then
  echo "tools/construire-sdl.sh construit SDL3 pour Linux, ou pour Windows par « --mingw » : ce poste est $(uname -s)" >&2; exit 1
fi
# Le code est indépendant de sa position : la bibliothèque se lie aussi dans un exécutable qui l'est (le cas d'office de g++
# sous Ubuntu et Debian). Ni Wayland ni l'écran sans serveur (KMS) : X11, que XWayland sert aussi.
construit "$B/linux-$ARCH" -DSDL_STATIC_PIC=ON -DSDL_WAYLAND=OFF -DSDL_KMSDRM=OFF
mkdir -p "$(dirname "$POSTE")" || exit 1
cp "$B/linux-$ARCH/libSDL3.a" "$POSTE.partiel" && mv "$POSTE.partiel" "$POSTE" || exit 1
echo "SDL3 $VERSION pour ce poste : $POSTE ($(wc -c < "$POSTE") octets)"
