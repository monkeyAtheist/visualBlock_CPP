// fl_image.h — les images des programmes générés par Filaire (famille Image, 0.50).
// En-tête seul, C++17. Les pixels, les formats et les traitements sont dans image_codecs.cpp, la capture de l'écran et
// la visionneuse dans image_transport.cpp (image_transport.h) : copiés avec lui dans build/gen, et compilés avec le
// programme quand un VI se sert d'une image.
//
// Une image est une valeur : elle se copie comme un tableau, et ses copies ne partagent rien. Ses pixels ne sont
// recopiés que lorsqu'une copie change alors qu'une autre les voit encore (copie à l'écriture) : passer une image de
// bloc en bloc, de fil en fil, ne coûte rien.
//
// Les erreurs d'un bloc Image ont le code −15 (kImageError) : format inconnu, fichier abîmé, taille impossible, zone
// hors de l'image, capture hors de Windows. Lire ou écrire le fichier lui-même (introuvable, accès refusé, disque
// plein) lève l'erreur des fichiers, −3, comme les autres blocs de fichiers.
#pragma once

#include <atomic>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <new>
#include <string>
#include <utility>
#include <vector>

#include "fl_files.h"
#include "fl_runtime.h"
#include "image_transport.h"

namespace flrt {

// Code des erreurs d'image.
constexpr int32_t kImageError = -15;

class Image {
public:
    Image() = default;
    explicit Image(fl::img::Raster r)
    {
        if (r.width > 0 && r.height > 0) data_ = std::make_shared<fl::img::Raster>(std::move(r));
    }

    int32_t width() const { return data_ ? data_->width : 0; }
    int32_t height() const { return data_ ? data_->height : 0; }
    bool empty() const { return !data_; }
    const fl::img::Raster& raster() const
    {
        static const fl::img::Raster none;
        return data_ ? *data_ : none;
    }
    // Les pixels, à modifier : recopiés d'abord si une autre copie de l'image les voit.
    fl::img::Raster& edit()
    {
        if (!data_) data_ = std::make_shared<fl::img::Raster>();
        else if (data_.use_count() > 1) data_ = std::make_shared<fl::img::Raster>(*data_);
        else std::atomic_thread_fence(std::memory_order_acquire);   // l'IHM a pu les lire, d'un autre fil, jusqu'à l'instant
        return *data_;
    }
    // Les pixels, tels qu'ils sont, pour qui les montre pendant que le diagramme continue (fl_panel.h) : quatre octets par pixel.
    std::shared_ptr<const std::uint8_t> pixels() const
    {
        return data_ ? std::shared_ptr<const std::uint8_t>(data_, data_->rgba.data()) : std::shared_ptr<const std::uint8_t>();
    }
    bool shares(const Image& other) const { return data_ == other.data_; }

private:
    std::shared_ptr<fl::img::Raster> data_;
};

inline bool operator==(const Image& a, const Image& b)
{
    return a.shares(b) || (a.width() == b.width() && a.height() == b.height() && a.raster().rgba == b.raster().rgba);
}
inline bool operator!=(const Image& a, const Image& b) { return !(a == b); }

inline std::string to_string(const Image& im)
{
    if (im.empty()) return "image vide";
    return "image " + std::to_string(im.width()) + " × " + std::to_string(im.height());
}

namespace image_detail {

inline std::string origin(const char* where) { return where ? where : ""; }

[[noreturn]] inline void fail(const std::string& what, const char* where) { throw Error(kImageError, what, origin(where)); }

// Ce que refusent les codecs et les traitements, sous le code −15 ; une image trop grande pour la mémoire aussi.
template <typename F>
inline auto guard(const char* where, F&& f) -> decltype(f())
{
    try {
        return f();
    } catch (const fl::img::Failure& e) {
        fail(e.what(), where);
    } catch (const std::bad_alloc&) {
        fail("pas assez de mémoire pour cette image", where);
    }
}

// Les pixels d'une image qui en a.
inline const fl::img::Raster& pixels(const Image& im, const char* where)
{
    if (im.empty()) fail("l'image est vide : aucun bloc ne l'a encore produite (« Lire une image », « Nouvelle image », une capture…)", where);
    return im.raster();
}

inline uint32_t argb(const uint8_t* p)
{
    return (uint32_t(p[3]) << 24) | (uint32_t(p[0]) << 16) | (uint32_t(p[1]) << 8) | uint32_t(p[2]);
}

}  // namespace image_detail

// ------------------------------------------------------------------------------------------------------------------
// Fichiers et capture
// ------------------------------------------------------------------------------------------------------------------

// « Lire une image » : PNG, BMP ou JPEG, reconnu à son contenu.
inline Image image_read(const std::string& path, const char* where)
{
    const std::string bytes = file_bytes(path, where);
    return image_detail::guard(where, [&] {
        try {
            return Image(fl::img::decode(reinterpret_cast<const uint8_t*>(bytes.data()), bytes.size()));
        } catch (const fl::img::Failure& e) {
            throw fl::img::Failure("l'image « " + path + " » ne se lit pas : " + e.what());
        }
    });
}

// « Écrire une image » : le format selon l'extension (.png, .bmp, .jpg ou .jpeg) ; la qualité, de 1 à 100, pour le JPEG.
inline void image_write(const Image& im, const std::string& path, int32_t quality, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    const fl::img::Format format = fl::img::formatOfName(path);
    if (format == fl::img::Format::Unknown)
        image_detail::fail("« " + path + " » : l'extension choisit le format de l'image : .png, .bmp, .jpg ou .jpeg", where);
    if (format == fl::img::Format::Jpeg && (quality < 1 || quality > 100))
        image_detail::fail("la qualité d'un JPEG va de 1 à 100 (reçu " + std::to_string(quality) + ")", where);
    const std::vector<uint8_t> bytes = image_detail::guard(where, [&] {
        return format == fl::img::Format::Png ? fl::img::encodePng(r) : format == fl::img::Format::Bmp ? fl::img::encodeBmp(r) : fl::img::encodeJpeg(r, quality);
    });
    write_bytes(path, std::string(bytes.begin(), bytes.end()), "wb", "impossible d'écrire l'image", where);
}

// « Capturer l'écran » : l'écran principal, ou tous les écrans (le bureau entier).
inline Image image_capture_screen(bool all, const char* where)
{
    return image_detail::guard(where, [&] { return Image(fl::img::captureScreen(all)); });
}

// « Capturer une zone de l'écran ».
inline Image image_capture_zone(int32_t x, int32_t y, int32_t width, int32_t height, const char* where)
{
    return image_detail::guard(where, [&] { return Image(fl::img::captureZone(x, y, width, height)); });
}

// « Capturer une fenêtre » : la fenêtre d'un fil « fenêtre » (fl_system.h), même cachée derrière d'autres. Un modèle,
// pour que cet en-tête n'ait pas besoin de la famille Système quand le programme ne capture pas de fenêtre.
template <class W>
inline Image image_capture_window(const W& w, const char* where)
{
    if (w.handle == 0) image_detail::fail("aucune fenêtre sur ce fil : rien n'a été trouvé (« trouvée ? » le dit)", where);
    return image_detail::guard(where, [&] { return Image(fl::img::captureWindow(w.handle, w.title)); });
}

// « Montrer l'image » : écrite en PNG dans le dossier temporaire, puis ouverte dans la visionneuse du système ; rend le
// chemin du fichier. Chaque appel écrit un fichier neuf, que la visionneuse montre à part.
inline std::string image_show(const Image& im, const std::string& title, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    // Le titre, dans le nom du fichier (que la visionneuse affiche) : lettres, chiffres, espaces, - et _.
    std::string name;
    for (std::size_t i = 0; i < title.size() && name.size() < 60; ++i) {
        const unsigned char c = static_cast<unsigned char>(title[i]);
        if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == ' ' || c == '-' || c == '_' || c >= 0x80) name += static_cast<char>(c);
        else name += '_';
    }
    while (!name.empty() && (static_cast<unsigned char>(name.back()) & 0xC0) == 0x80) name.pop_back();   // pas de caractère coupé
    if (!name.empty() && (static_cast<unsigned char>(name.back()) & 0x80)) name.pop_back();
    if (name.empty()) name = "image";
    static std::atomic<uint32_t> counter{0};
    const std::string folder = temporary_folder(where);
    const std::string stamp = std::to_string(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::system_clock::now().time_since_epoch()).count());
    const std::string path = path_join({folder, "filaire-" + name + "-" + stamp + "-" + std::to_string(++counter) + ".png"});
    const std::vector<uint8_t> bytes = image_detail::guard(where, [&] { return fl::img::encodePng(r); });
    write_bytes(path, std::string(bytes.begin(), bytes.end()), "wb", "impossible d'écrire l'image à montrer", where);
    image_detail::guard(where, [&] { fl::img::openViewer(path); });
    return path;
}

// ------------------------------------------------------------------------------------------------------------------
// Créer et mesurer
// ------------------------------------------------------------------------------------------------------------------

// « Nouvelle image » : de cette taille, remplie de cette couleur (0xAARRGGBB). 0 × 0 : l'image vide.
inline Image image_new(int32_t width, int32_t height, uint32_t color, const char* where)
{
    return image_detail::guard(where, [&] { return Image(fl::img::blank(width, height, color)); });
}

// « Taille de l'image » : 0 × 0 pour l'image vide.
inline void image_size(const Image& im, int32_t& width, int32_t& height)
{
    width = im.width();
    height = im.height();
}

namespace image_detail {

inline void inside(const Image& im, int32_t x, int32_t y, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    if (x < 0 || y < 0 || x >= r.width || y >= r.height)
        image_detail::fail("le pixel (" + std::to_string(x) + ", " + std::to_string(y) + ") est hors de l'image de " + std::to_string(r.width) + " × " +
                               std::to_string(r.height) + " (de 0 à " + std::to_string(r.width - 1) + ", de 0 à " + std::to_string(r.height - 1) + ")",
                           where);
}

}  // namespace image_detail

// « Lire un pixel » : sa couleur (0xAARRGGBB) et ses composantes.
inline uint32_t image_pixel(const Image& im, int32_t x, int32_t y, uint8_t& red, uint8_t& green, uint8_t& blue, uint8_t& alpha, const char* where)
{
    image_detail::inside(im, x, y, where);
    const uint8_t* p = &im.raster().rgba[(static_cast<std::size_t>(y) * static_cast<std::size_t>(im.width()) + static_cast<std::size_t>(x)) * 4];
    red = p[0];
    green = p[1];
    blue = p[2];
    alpha = p[3];
    return image_detail::argb(p);
}

// « Écrire un pixel ».
inline Image image_set_pixel(const Image& im, int32_t x, int32_t y, uint32_t color, const char* where)
{
    image_detail::inside(im, x, y, where);
    Image out = im;
    fl::img::Raster& r = out.edit();
    uint8_t* p = &r.rgba[(static_cast<std::size_t>(y) * static_cast<std::size_t>(r.width) + static_cast<std::size_t>(x)) * 4];
    p[0] = static_cast<uint8_t>(color >> 16);
    p[1] = static_cast<uint8_t>(color >> 8);
    p[2] = static_cast<uint8_t>(color);
    p[3] = static_cast<uint8_t>(color >> 24);
    return out;
}

// « Couleur (RVBA) » et « Composantes d'une couleur » : une couleur tient dans un entier 0xAARRGGBB.
inline uint32_t color_make(uint8_t red, uint8_t green, uint8_t blue, uint8_t alpha)
{
    return (uint32_t(alpha) << 24) | (uint32_t(red) << 16) | (uint32_t(green) << 8) | uint32_t(blue);
}
inline void color_split(uint32_t color, uint8_t& red, uint8_t& green, uint8_t& blue, uint8_t& alpha)
{
    alpha = static_cast<uint8_t>(color >> 24);
    red = static_cast<uint8_t>(color >> 16);
    green = static_cast<uint8_t>(color >> 8);
    blue = static_cast<uint8_t>(color);
}

// « Histogramme » : 256 comptes, de la luminance ou d'une composante.
inline std::vector<int32_t> image_histogram(const Image& im, const std::string& channel, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    const int c = channel == "red" ? 1 : channel == "green" ? 2 : channel == "blue" ? 3 : channel == "alpha" ? 4 : 0;
    const std::vector<uint32_t> h = fl::img::histogram(r, c);
    return std::vector<int32_t>(h.begin(), h.end());
}

// « Comparer deux images » : identiques ? ; l'écart moyen et le plus grand écart des composantes, le nombre de pixels
// qui diffèrent, et l'image des écarts. Deux images vides sont identiques.
inline bool image_compare(const Image& a, const Image& b, double& mean, int32_t& maximum, int32_t& count, Image& difference, const char* where)
{
    if (a.empty() && b.empty()) {
        mean = 0;
        maximum = 0;
        count = 0;
        difference = Image();
        return true;
    }
    if (a.empty() || b.empty())
        image_detail::fail(std::string("l'une des deux images est vide, l'autre fait ") + std::to_string(a.empty() ? b.width() : a.width()) + " × " +
                               std::to_string(a.empty() ? b.height() : a.height()),
                           where);
    fl::img::Difference d = image_detail::guard(where, [&] { return fl::img::compare(a.raster(), b.raster()); });
    mean = d.mean;
    maximum = d.maximum;
    count = d.pixels;
    difference = Image(std::move(d.image));
    return d.pixels == 0;
}

// ------------------------------------------------------------------------------------------------------------------
// Transformer
// ------------------------------------------------------------------------------------------------------------------

inline Image image_crop(const Image& im, int32_t x, int32_t y, int32_t width, int32_t height, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    return image_detail::guard(where, [&] { return Image(fl::img::crop(r, x, y, width, height)); });
}

inline Image image_resize(const Image& im, int32_t width, int32_t height, const std::string& method, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    if (width == 0 && height == 0) return im;
    return image_detail::guard(where, [&] { return Image(fl::img::resize(r, width, height, method != "nearest")); });
}

inline Image image_rotate(const Image& im, int32_t degrees, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    if (degrees % 90 != 0) image_detail::fail("l'image pivote d'un quart de tour : 90, 180 ou 270 degrés (reçu " + std::to_string(degrees) + ")", where);
    const int turns = ((degrees / 90) % 4 + 4) % 4;
    if (turns == 0) return im;
    return image_detail::guard(where, [&] { return Image(fl::img::rotate(r, turns)); });
}

inline Image image_flip(const Image& im, const std::string& direction, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    return image_detail::guard(where, [&] { return Image(fl::img::flip(r, direction != "vertical")); });
}

// « Coller une image » : à (x, y) sur le fond, selon sa transparence ; ce qui déborde est coupé.
inline Image image_paste(const Image& background, const Image& im, int32_t x, int32_t y, const char* where)
{
    const fl::img::Raster& bg = image_detail::pixels(background, where);
    if (im.empty()) return background;
    return image_detail::guard(where, [&] { return Image(fl::img::paste(bg, im.raster(), x, y)); });
}

// ------------------------------------------------------------------------------------------------------------------
// Retoucher
// ------------------------------------------------------------------------------------------------------------------

inline Image image_gray(const Image& im, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    return image_detail::guard(where, [&] { return Image(fl::img::grayscale(r)); });
}

// « Seuil » : blanc à partir du seuil (de 0 à 255), noir en dessous ; négatif : choisi d'après l'image (Otsu).
inline Image image_threshold(const Image& im, int32_t level, int32_t& used, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    if (level > 256) image_detail::fail("le seuil va de 0 à 255 (−1 : choisi d'après l'image ; reçu " + std::to_string(level) + ")", where);
    int chosen = 0;
    Image out = image_detail::guard(where, [&] { return Image(fl::img::threshold(r, level, &chosen)); });
    used = chosen;
    return out;
}

inline Image image_brightness_contrast(const Image& im, double brightness, double contrast, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    if (!(brightness >= -100 && brightness <= 100) || !(contrast >= -100 && contrast <= 100))
        image_detail::fail("la luminosité et le contraste vont de −100 à 100 (reçu " + to_string(brightness) + " et " + to_string(contrast) + ")", where);
    if (brightness == 0 && contrast == 0) return im;
    return image_detail::guard(where, [&] { return Image(fl::img::brightnessContrast(r, brightness, contrast)); });
}

inline Image image_blur(const Image& im, double radius, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    if (!(radius >= 0)) image_detail::fail("le rayon du flou est positif, en pixels (reçu " + to_string(radius) + ")", where);
    if (radius == 0) return im;
    return image_detail::guard(where, [&] { return Image(fl::img::blur(r, radius)); });
}

inline Image image_edges(const Image& im, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    return image_detail::guard(where, [&] { return Image(fl::img::edges(r)); });
}

inline Image image_negative(const Image& im, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    return image_detail::guard(where, [&] { return Image(fl::img::negative(r)); });
}

inline Image image_draw_rectangle(const Image& im, int32_t x, int32_t y, int32_t width, int32_t height, uint32_t color, int32_t thickness, bool filled,
                                  const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    if (thickness < 1) image_detail::fail("l'épaisseur du trait est d'au moins 1 pixel (reçu " + std::to_string(thickness) + ")", where);
    return image_detail::guard(where, [&] { return Image(fl::img::drawRectangle(r, x, y, width, height, color, filled, thickness)); });
}

inline Image image_draw_line(const Image& im, int32_t x0, int32_t y0, int32_t x1, int32_t y1, uint32_t color, int32_t thickness, const char* where)
{
    const fl::img::Raster& r = image_detail::pixels(im, where);
    if (thickness < 1) image_detail::fail("l'épaisseur du trait est d'au moins 1 pixel (reçu " + std::to_string(thickness) + ")", where);
    return image_detail::guard(where, [&] { return Image(fl::img::drawLine(r, x0, y0, x1, y1, color, thickness)); });
}

// ------------------------------------------------------------------------------------------------------------------
// Tableaux : une ligne du tableau par ligne de l'image, de haut en bas (tableau[y][x])
// ------------------------------------------------------------------------------------------------------------------

// « Image en tableau de gris » : la luminance de chaque pixel, de 0 (noir) à 255 (blanc).
inline std::vector<std::vector<uint8_t>> image_to_gray(const Image& im)
{
    const fl::img::Raster& r = im.raster();
    std::vector<std::vector<uint8_t>> out(static_cast<std::size_t>(r.height), std::vector<uint8_t>(static_cast<std::size_t>(r.width)));
    const fl::img::Raster g = r.width > 0 ? fl::img::grayscale(r) : r;
    for (std::size_t y = 0; y < out.size(); ++y)
        for (std::size_t x = 0; x < out[y].size(); ++x) out[y][x] = g.rgba[(y * static_cast<std::size_t>(r.width) + x) * 4];
    return out;
}

// « Image en tableau de couleurs » : 0xAARRGGBB pour chaque pixel.
inline std::vector<std::vector<uint32_t>> image_to_colors(const Image& im)
{
    const fl::img::Raster& r = im.raster();
    std::vector<std::vector<uint32_t>> out(static_cast<std::size_t>(r.height), std::vector<uint32_t>(static_cast<std::size_t>(r.width)));
    for (std::size_t y = 0; y < out.size(); ++y)
        for (std::size_t x = 0; x < out[y].size(); ++x) out[y][x] = image_detail::argb(&r.rgba[(y * static_cast<std::size_t>(r.width) + x) * 4]);
    return out;
}

namespace image_detail {

template <class T>
inline Image fromRows(const std::vector<std::vector<T>>& rows, const char* where, void (*put)(uint8_t*, T))
{
    if (rows.empty() || rows[0].empty()) {
        for (const auto& row : rows)
            if (!row.empty()) fail("les lignes du tableau n'ont pas toutes la même longueur : une image est un rectangle", where);
        return Image();
    }
    const std::size_t width = rows[0].size();
    for (std::size_t y = 0; y < rows.size(); ++y)
        if (rows[y].size() != width)
            fail("les lignes du tableau n'ont pas toutes la même longueur (la ligne 0 en a " + std::to_string(width) + ", la ligne " + std::to_string(y) +
                     " " + std::to_string(rows[y].size()) + ") : une image est un rectangle",
                 where);
    const std::string bad = fl::img::badSize(static_cast<int64_t>(width), static_cast<int64_t>(rows.size()));
    if (!bad.empty()) fail(bad, where);
    return guard(where, [&] {
        fl::img::Raster r;
        r.width = static_cast<int32_t>(width);
        r.height = static_cast<int32_t>(rows.size());
        r.rgba.resize(width * rows.size() * 4);
        for (std::size_t y = 0; y < rows.size(); ++y)
            for (std::size_t x = 0; x < width; ++x) put(&r.rgba[(y * width + x) * 4], rows[y][x]);
        return Image(std::move(r));
    });
}

}  // namespace image_detail

// « Tableau de gris en image » : un pixel gris, opaque, par valeur.
inline Image image_from_gray(const std::vector<std::vector<uint8_t>>& rows, const char* where)
{
    return image_detail::fromRows<uint8_t>(rows, where, [](uint8_t* p, uint8_t v) {
        p[0] = p[1] = p[2] = v;
        p[3] = 255;
    });
}

// « Tableau de couleurs en image » : 0xAARRGGBB par pixel.
inline Image image_from_colors(const std::vector<std::vector<uint32_t>>& rows, const char* where)
{
    return image_detail::fromRows<uint32_t>(rows, where, [](uint8_t* p, uint32_t c) {
        p[0] = static_cast<uint8_t>(c >> 16);
        p[1] = static_cast<uint8_t>(c >> 8);
        p[2] = static_cast<uint8_t>(c);
        p[3] = static_cast<uint8_t>(c >> 24);
    });
}

}  // namespace flrt
