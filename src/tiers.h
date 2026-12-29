// tiers.h — les bibliothèques tierces que Filaire donne aux programmes qui les demandent : SDL3 et Dear ImGui, pour la
// fenêtre de bureau d'une vue dessinée (view.h, « window.kind »). Ce sont les seules : ni l'outil, ni le code qu'il génère
// pour un programme sans fenêtre de bureau n'en dépendent.
//
// Elles sont dans le dossier « tiers » de Filaire, à côté de l'outil (tiers/LISEZ-MOI.md) :
//   tiers/imgui/                      les sources de Dear ImGui, compilées avec le programme
//   tiers/sdl3/include/SDL3/          les en-têtes de SDL3
//   tiers/sdl3/<cible>/libSDL3.a      SDL3 déjà compilée, en bibliothèque statique : « mingw-x86_64 »
// Elles ne sont pas embarquées dans l'outil comme ses autres ressources : dix mégaoctets, qui en feraient quarante de
// plus dans embedded_assets.cpp.
//
// Ce que le poste compile d'elles se garde hors des projets, une fois pour tous (thirdPartyCache) : les objets de Dear
// ImGui, un dossier par compilateur ; et la SDL3 d'une cible que Filaire ne livre pas compilée, que construit
// tools/construire-sdl.sh (sdl3/<cible>/libSDL3.a).
#pragma once

#include <string>
#include <vector>

#include "toolchain.h"
#include "util.h"

namespace fl {

// Le dossier « tiers » : celui que nomme la variable d'environnement FILAIRE_TIERS ; sinon celui de la racine de
// développement (--dev) ; sinon celui qui est à côté de l'outil, ou un cran au-dessus (out/filaire). Un chemin vide s'il
// n'est nulle part.
fs::path thirdPartyDir();
// Où le poste garde ce qu'il compile des bibliothèques tierces : FILAIRE_CACHE_TIERS ; sinon %LOCALAPPDATA%\Filaire\Tiers
// sous Windows, ~/.cache/filaire/tiers ailleurs. Un chemin vide si le poste ne donne aucun de ces dossiers.
fs::path thirdPartyCache();

// La cible d'un compilateur (Toolchain::target), nommée comme les dossiers de SDL3 : « mingw-x86_64 », « linux-x86_64 »,
// « linux-aarch64 » ; vide pour une cible que la fenêtre de bureau ne connaît pas (MSVC).
std::string thirdPartyTarget(const std::string& triple);

// Un nom court et stable pour ce texte, seize chiffres hexadécimaux : le dossier où le cache range les objets d'un
// compilateur et de ses options.
std::string thirdPartyKey(const std::string& text);

// Ce qu'il faut à la compilation d'un programme à fenêtre de bureau : le dossier « tiers », les sources de Dear ImGui,
// les dossiers d'en-têtes, le cache du poste. kit.error dit ce qui manque, s'il manque quelque chose : la compilation
// le rendra (compilePlan), la génération du code ne s'en soucie pas.
void fillDesktopKit(DesktopKit& kit);

// La bibliothèque SDL3 à lier pour ce compilateur : celle que nomme FILAIRE_SDL ; sinon celle du dossier « tiers » pour
// sa cible ; sinon celle que le poste a construite (le cache). Vide, et pourquoi, s'il n'y en a pas.
std::string desktopLibrary(const DesktopKit& kit, const Toolchain& toolchain, std::string& why);

// La notice des bibliothèques tierces d'un programme à fenêtre de bureau : leurs noms, leurs versions, leurs licences
// (tiers/NOTICE.txt), à poser à côté de l'exécutable sous son nom suivi de kDesktopNotice. Faux si le dossier « tiers »
// ne la donne pas.
extern const char* const kDesktopNotice;   // « .licences.txt »
bool desktopNotice(const DesktopKit& kit, std::string& text);

}  // namespace fl
