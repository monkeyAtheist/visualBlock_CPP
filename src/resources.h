// resources.h — ressources de l'outil (éditeur web, blocs de base, runtime, exemples).
// Elles sont embarquées dans l'exécutable (embedded_assets.cpp, produit par « filaire embed »).
// En mode développement (--dev <dossier des sources>), elles sont relues sur disque à chaque accès.
#pragma once

#include <cstddef>
#include <string>
#include <vector>

#include "util.h"

namespace fl {

struct EmbeddedAsset {
    const char* path;             // ex. "web/index.html"
    const unsigned char* data;
    std::size_t size;
};

// Définis dans embedded_assets.cpp (fichier généré).
extern const EmbeddedAsset kEmbeddedAssets[];
extern const std::size_t kEmbeddedAssetCount;

void setResourceDevRoot(const fs::path& root);
// La racine de développement (--dev), ou un chemin vide : ce que l'outil lit hors de ses ressources s'y cherche d'abord
// (le dossier « tiers », tiers.h).
fs::path resourceDevRoot();
bool loadResource(const std::string& path, std::string& out);
// Chemins des ressources dont le nom commence par prefix (ex. "examples/").
std::vector<std::string> listResources(const std::string& prefix);

// Régénère embedded_assets.cpp à partir des dossiers web/, resources/ et examples/ de sourceRoot.
bool writeEmbeddedAssets(const fs::path& sourceRoot, const fs::path& outputCpp, std::string& err);

}  // namespace fl
