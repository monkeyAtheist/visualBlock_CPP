// image_transport.h — l'image d'un programme (Filaire 0.50) : ses pixels, ses formats (PNG, BMP, JPEG), ses
// traitements, la capture de l'écran et la visionneuse du système.
//
// Ce fichier ne connaît ni les diagrammes ni le runtime de Filaire : fl_image.h s'en sert pour les blocs de la famille
// « Image », et lit ou écrit les fichiers. Il n'inclut que la bibliothèque standard : les codecs et les traitements
// sont dans image_codecs.cpp, la capture et la visionneuse dans image_transport.cpp, compilés à part ; <windows.h> et
// ses macros ne sortent pas de ce dernier.
//
// Une image est rangée en RVBA, 8 bits par composante, ligne par ligne depuis le haut, sans marge : le pixel (x, y)
// commence à l'octet 4 × (y × largeur + x). La transparence est droite (non prémultipliée) : 255 opaque, 0 transparent.
// Une couleur tient dans un entier 0xAARRGGBB, l'alpha dans l'octet de poids fort.
//
// Les échecs sont des std::runtime_error (Failure) dont le message, en français, se lit tel quel.
#pragma once

#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace fl::img {

struct Failure : std::runtime_error {
    using std::runtime_error::runtime_error;
};

// Ce que ce système n'offre pas : hors de Windows, la capture de l'écran.
struct Unsupported : Failure {
    using Failure::Failure;
};

// La plus grande image : 2²⁸ pixels (un gigaoctet en RVBA), et 65 535 pixels de côté au plus.
constexpr std::int64_t kMaxPixels = std::int64_t(1) << 28;
constexpr std::int32_t kMaxSide = 65535;

struct Raster {
    std::int32_t width = 0;
    std::int32_t height = 0;
    std::vector<std::uint8_t> rgba;   // 4 × width × height octets
};

// Une image de cette taille, remplie de cette couleur ; une taille négative, nulle ou trop grande lève Failure (« la
// taille 0 × 480 … »), sauf 0 × 0, l'image vide.
Raster blank(std::int32_t width, std::int32_t height, std::uint32_t argb);
// Le message d'une taille impossible, ou vide si elle convient.
std::string badSize(std::int64_t width, std::int64_t height);

// ------------------------------------------------------------------------------------------------------------------
// Formats
// ------------------------------------------------------------------------------------------------------------------

enum class Format { Unknown, Png, Bmp, Jpeg };
// Le format d'un contenu, à ses premiers octets ; Unknown sinon.
Format sniff(const std::uint8_t* data, std::size_t size);
// Le format d'un nom de fichier, à son extension (« .png », « .bmp », « .jpg », « .jpeg », sans souci de la casse).
Format formatOfName(const std::string& path);
const char* formatName(Format f);   // « PNG », « BMP », « JPEG »

// Le contenu d'un fichier image, décodé ; Failure dit ce qui ne va pas (« ce n'est pas une image PNG, BMP ou JPEG »,
// « le PNG est abîmé : … », « le JPEG utilise le codage arithmétique, que Filaire ne lit pas »).
Raster decode(const std::uint8_t* data, std::size_t size);
Raster decodePng(const std::uint8_t* data, std::size_t size);
Raster decodeBmp(const std::uint8_t* data, std::size_t size);
Raster decodeJpeg(const std::uint8_t* data, std::size_t size);   // classique et progressif ; l'orientation EXIF appliquée

// L'image encodée. Le PNG garde la transparence (RVB seul si l'image est opaque, gris si elle est grise) ; le BMP est
// en 24 bits si l'image est opaque, en 32 bits avec la transparence sinon ; le JPEG perd la transparence, et sa qualité
// va de 1 à 100 (gris si l'image est grise).
std::vector<std::uint8_t> encodePng(const Raster& r);
std::vector<std::uint8_t> encodeBmp(const Raster& r);
std::vector<std::uint8_t> encodeJpeg(const Raster& r, int quality);

// Inflate et deflate (zlib, RFC 1950 et 1951), pour le PNG ; exposés pour les essais.
std::vector<std::uint8_t> zlibCompress(const std::uint8_t* data, std::size_t size);
std::vector<std::uint8_t> zlibDecompress(const std::uint8_t* data, std::size_t size, std::size_t expected);
std::uint32_t crc32(const std::uint8_t* data, std::size_t size, std::uint32_t crc = 0);

// ------------------------------------------------------------------------------------------------------------------
// Traitements : chacun rend une image neuve
// ------------------------------------------------------------------------------------------------------------------

Raster crop(const Raster& r, std::int32_t x, std::int32_t y, std::int32_t width, std::int32_t height);
// Une taille à 0 garde les proportions d'après l'autre ; les deux à 0 rendent l'image telle quelle. smooth : bilinéaire
// en agrandissant, la moyenne des pixels couverts en réduisant ; sinon le plus proche.
Raster resize(const Raster& r, std::int32_t width, std::int32_t height, bool smooth);
Raster rotate(const Raster& r, int quarterTurns);   // dans le sens des aiguilles d'une montre : 1, 2 ou 3
Raster flip(const Raster& r, bool horizontal);      // horizontal : la gauche passe à droite
// L'image collée à (x, y) sur le fond, selon sa transparence ; ce qui déborde est coupé.
Raster paste(const Raster& background, const Raster& r, std::int32_t x, std::int32_t y);
Raster grayscale(const Raster& r);   // la luminance (0,299 R + 0,587 V + 0,114 B), la transparence gardée
// Noir ou blanc selon la luminance : blanc à partir du seuil. Un seuil négatif est choisi d'après l'image (méthode
// d'Otsu) ; *used reçoit le seuil employé.
Raster threshold(const Raster& r, int level, int* used);
// Luminosité et contraste, de −100 à 100 chacun ; 0 et 0 laissent l'image telle quelle.
Raster brightnessContrast(const Raster& r, double brightness, double contrast);
Raster blur(const Raster& r, double radius);   // flou gaussien : le rayon est son écart type, en pixels
Raster edges(const Raster& r);                 // la norme du gradient de Sobel de la luminance, en gris
Raster negative(const Raster& r);              // les couleurs inversées, la transparence gardée
// L'histogramme de la luminance (channel 0) ou d'une composante (1 rouge, 2 vert, 3 bleu, 4 alpha) : 256 comptes.
std::vector<std::uint32_t> histogram(const Raster& r, int channel);

struct Difference {
    double mean = 0;            // l'écart moyen des composantes, de 0 à 255
    std::int32_t maximum = 0;   // le plus grand écart d'une composante
    std::int32_t pixels = 0;    // les pixels qui diffèrent d'au moins une composante
    Raster image;               // l'écart de chaque composante, opaque
};
// Deux images de même taille (Failure sinon).
Difference compare(const Raster& a, const Raster& b);

// Dessiner, en mélangeant selon la transparence de la couleur. Un rectangle plein ou son contour de cette épaisseur ;
// une ligne de cette épaisseur.
Raster drawRectangle(const Raster& r, std::int32_t x, std::int32_t y, std::int32_t width, std::int32_t height, std::uint32_t argb, bool filled,
                     std::int32_t thickness);
Raster drawLine(const Raster& r, std::int32_t x0, std::int32_t y0, std::int32_t x1, std::int32_t y1, std::uint32_t argb, std::int32_t thickness);

// ------------------------------------------------------------------------------------------------------------------
// L'écran et la visionneuse
// ------------------------------------------------------------------------------------------------------------------

// L'écran principal, ou tous les écrans ensemble (le bureau virtuel) ; une zone de l'écran, en pixels depuis le coin en
// haut à gauche de l'écran principal (ce qui sort des écrans est noir) ; une fenêtre de Windows (sa poignée ; son
// titre, pour les messages), même cachée derrière d'autres. Hors de Windows : Unsupported. Une capture est opaque.
Raster captureScreen(bool allScreens);
Raster captureZone(std::int32_t x, std::int32_t y, std::int32_t width, std::int32_t height);
Raster captureWindow(std::uint64_t handle, const std::string& title);

// Ce fichier (chemin UTF-8) ouvert par le programme que le système lui associe, sans attendre qu'il se ferme :
// ShellExecute sous Windows, xdg-open sous Linux, open sous macOS.
void openViewer(const std::string& path);

}  // namespace fl::img
