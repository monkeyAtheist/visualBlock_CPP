#include "resources.h"

#include <algorithm>
#include <system_error>

namespace fl {

namespace {
fs::path g_devRoot;
bool g_hasDevRoot = false;

void collectFiles(const fs::path& root, const fs::path& dir, std::vector<std::string>& out)
{
    std::error_code ec;
    if (!fs::is_directory(dir, ec)) return;
    for (const auto& entry : fs::recursive_directory_iterator(dir, ec)) {
        if (!entry.is_regular_file(ec)) continue;
        const std::string rel = fromPath(fs::relative(entry.path(), root, ec));
        if (rel.find("/build/") != std::string::npos) continue;   // jamais les produits de build des exemples
        out.push_back(rel);
    }
}
}  // namespace

void setResourceDevRoot(const fs::path& root)
{
    g_devRoot = root;
    g_hasDevRoot = true;
}

fs::path resourceDevRoot()
{
    return g_hasDevRoot ? g_devRoot : fs::path();
}

bool loadResource(const std::string& path, std::string& out)
{
    if (path.find("..") != std::string::npos) return false;
    if (g_hasDevRoot && readFile(g_devRoot / toPath(path), out)) return true;
    for (std::size_t i = 0; i < kEmbeddedAssetCount; ++i) {
        if (path == kEmbeddedAssets[i].path) {
            out.assign(reinterpret_cast<const char*>(kEmbeddedAssets[i].data), kEmbeddedAssets[i].size);
            return true;
        }
    }
    return false;
}

std::vector<std::string> listResources(const std::string& prefix)
{
    std::vector<std::string> out;
    if (g_hasDevRoot) {
        std::vector<std::string> all;
        for (const char* top : {"web", "resources", "examples"}) collectFiles(g_devRoot, g_devRoot / top, all);
        for (const std::string& p : all)
            if (startsWith(p, prefix)) out.push_back(p);
    }
    if (out.empty()) {
        for (std::size_t i = 0; i < kEmbeddedAssetCount; ++i)
            if (startsWith(kEmbeddedAssets[i].path, prefix)) out.push_back(kEmbeddedAssets[i].path);
    }
    std::sort(out.begin(), out.end());
    return out;
}

bool writeEmbeddedAssets(const fs::path& sourceRoot, const fs::path& outputCpp, std::string& err)
{
    std::vector<std::string> files;
    for (const char* top : {"web", "resources", "examples"}) collectFiles(sourceRoot, sourceRoot / top, files);
    std::sort(files.begin(), files.end());
    if (files.empty()) {
        err = "aucune ressource trouvée sous « " + nativePath(sourceRoot) + " » (dossiers web, resources, examples)";
        return false;
    }

    std::string cpp;
    cpp += "// Fichier généré par « filaire embed » — ne pas modifier à la main.\n";
    cpp += "// Contient l'éditeur web, les blocs de base, le runtime et les exemples.\n";
    cpp += "#include \"resources.h\"\n\nnamespace fl {\n\nnamespace {\n";
    for (std::size_t i = 0; i < files.size(); ++i) {
        std::string data;
        if (!readFile(sourceRoot / toPath(files[i]), data)) {
            err = "lecture impossible : " + files[i];
            return false;
        }
        cpp += "\n// " + files[i] + "\nconst unsigned char kData" + std::to_string(i) + "[] = {";
        // Tableau d'octets en décimal : accepté par tous les compilateurs, quelle que soit la taille.
        for (std::size_t k = 0; k < data.size(); ++k) {
            if (k % 32 == 0) cpp += "\n";
            cpp += std::to_string(static_cast<unsigned>(static_cast<unsigned char>(data[k])));
            cpp += ',';
        }
        cpp += "0};\n";   // octet final : évite un tableau vide pour un fichier vide
    }
    cpp += "\n}  // namespace\n\nconst EmbeddedAsset kEmbeddedAssets[] = {\n";
    for (std::size_t i = 0; i < files.size(); ++i) {
        std::string data;
        readFile(sourceRoot / toPath(files[i]), data);
        cpp += "    {\"" + files[i] + "\", kData" + std::to_string(i) + ", " + std::to_string(data.size()) + "},\n";
    }
    cpp += "};\n\nconst std::size_t kEmbeddedAssetCount = " + std::to_string(files.size()) + ";\n\n}  // namespace fl\n";
    return writeFile(outputCpp, cpp, &err);
}

}  // namespace fl
