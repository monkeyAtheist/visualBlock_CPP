// ui_picture.cpp — les images que le code d'un projet textuel donne à son IHM : ce que garde un élément qui en montre une, et la
// lecture d'un fichier PNG, JPEG ou BMP (image_codecs.cpp). Copié tel quel dans build/gen, quand l'IHM a un tel élément
// (ui_transport.h, « Pictures »).
#include "ui_transport.h"

#include <cstddef>
#include <cstdint>
#include <exception>
#include <filesystem>
#include <fstream>
#include <ios>
#include <iterator>
#include <memory>
#include <mutex>
#include <string>
#include <utility>
#include <vector>

#include "image_transport.h"
#include "panel_transport.h"

namespace flrt::ui {
namespace {

using Shared = std::shared_ptr<const fl::img::Raster>;

// L'emplacement d'une image. La fenêtre reçoit sa taille avec l'état, et en demande les pixels à part : ils ne changent plus une fois
// donnés, le programme peut donc en donner une autre pendant qu'elle les lit.
class PictureSlot : public fl::panel::Slot {
public:
    PictureSlot(const char* id_, const char* name_)
    {
        id = id_;
        name = name_;
        fl::panel::add(*this);
        const std::lock_guard<std::mutex> lock(mu_);
        changed_ = fl::panel::nextVersion();
    }

    void show(Shared image)
    {
        const std::lock_guard<std::mutex> lock(mu_);
        image_ = std::move(image);
        changed_ = fl::panel::nextVersion();
    }

    bool snapshot(std::uint64_t since, std::string& json, std::uint64_t& changed) const override
    {
        const std::lock_guard<std::mutex> lock(mu_);
        changed = changed_;
        if (changed <= since) return false;
        // Une image de la même taille en est une autre : son numéro le dit à la fenêtre.
        json += "{\"w\":" + std::to_string(image_ ? image_->width : 0) + ",\"h\":" + std::to_string(image_ ? image_->height : 0) + ",\"v\":" + std::to_string(changed_) + "}";
        return true;
    }
    bool picture(fl::panel::Picture& out) const override
    {
        const std::lock_guard<std::mutex> lock(mu_);
        out.width = image_ ? image_->width : 0;
        out.height = image_ ? image_->height : 0;
        out.pixels = image_ ? std::shared_ptr<const std::uint8_t>(image_, image_->rgba.data()) : nullptr;
        return true;
    }
    bool assign(const std::string&, bool, bool, std::string& error) override
    {
        error = "une image ne se règle pas depuis la fenêtre : c'est le programme qui la donne";
        return false;
    }
    void release() override {}
    void reset() override { show(nullptr); }
    std::uint64_t changed() const override
    {
        const std::lock_guard<std::mutex> lock(mu_);
        return changed_;
    }
    void trace(std::size_t) override {}
    bool trail(std::uint64_t, std::uint64_t, std::vector<fl::panel::Sample>&, std::uint64_t&) const override { return false; }

private:
    mutable std::mutex mu_;
    Shared image_;
    std::uint64_t changed_ = 0;
};

fl::panel::Slot* make(const char* id, const char* name) { return new PictureSlot(id, name); }

void set(fl::panel::Slot& slot, const unsigned char* pixels, int width, int height)
{
    if (!pixels || width < 1 || height < 1) {
        static_cast<PictureSlot&>(slot).show(nullptr);
        return;
    }
    const auto image = std::make_shared<fl::img::Raster>();
    image->width = width;
    image->height = height;
    image->rgba.assign(pixels, pixels + static_cast<std::size_t>(width) * static_cast<std::size_t>(height) * 4);
    static_cast<PictureSlot&>(slot).show(image);
}

// Lit ce fichier ; faux, et pourquoi, s'il ne se lit pas : l'élément garde l'image qu'il a.
bool load(fl::panel::Slot& slot, const char* path, std::string& why)
{
    try {
        std::ifstream in(std::filesystem::u8path(path), std::ios::binary);
        if (!in) {
            why = "le fichier ne s'ouvre pas";
            return false;
        }
        const std::vector<char> bytes{std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()};
        fl::img::Raster image = fl::img::decode(reinterpret_cast<const std::uint8_t*>(bytes.data()), bytes.size());
        static_cast<PictureSlot&>(slot).show(std::make_shared<fl::img::Raster>(std::move(image)));
        return true;
    } catch (const std::exception& e) {
        why = e.what();
        return false;
    }
}

}  // namespace

const Pictures& pictures()
{
    static const Pictures all = {make, set, load};
    return all;
}

}  // namespace flrt::ui
