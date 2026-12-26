// video_transport.h — la caméra et les fichiers vidéo d'un programme (Filaire 0.51).
//
// Ce fichier ne connaît ni les diagrammes ni le runtime de Filaire : fl_video.h s'en sert pour les blocs de la famille
// « Vidéo ». Il n'inclut que la bibliothèque standard et image_transport.h (une image de la vidéo est un fl::img::Raster).
//
// - La caméra (video_transport.cpp) : Media Foundation sous Windows, cherché à la demande (rien à lier) ; V4L2 sous
//   Linux. Une caméra ouverte a son fil de capture, qui garde la dernière image arrivée : lire, c'est attendre une image
//   plus récente que la dernière lue.
// - Les fichiers (video_avi.cpp) : l'AVI en MJPEG, écrit et lu partout, avec l'extension OpenDML au-delà d'un
//   gigaoctet ; l'AVI non compressé (RVB 24 et 32 bits) se lit aussi. Sous Windows, les autres vidéos (MP4, MOV, WMV,
//   AVI d'un autre codec) se lisent par Media Foundation (video_transport.cpp).
//
// Les échecs sont des std::runtime_error (Failure) dont le message, en français, se lit tel quel ; un fichier qu'on ne
// peut ouvrir, lire ou écrire lève FileFailure, qui porte la raison du système.
#pragma once

#include <cstdint>
#include <cstdio>
#include <memory>
#include <stdexcept>
#include <string>
#include <system_error>
#include <vector>

#include "image_transport.h"

namespace fl::vid {

using fl::img::Raster;

struct Failure : std::runtime_error {
    using std::runtime_error::runtime_error;
};

// Ce que ce système n'offre pas : la caméra hors de Windows et de Linux, un MP4 hors de Windows.
struct Unsupported : Failure {
    using Failure::Failure;
};

// Un fichier qu'on ne peut ouvrir, lire ou écrire : ce qu'on en faisait (« impossible d'écrire la vidéo »), son
// chemin, et la raison du système.
struct FileFailure : Failure {
    FileFailure(const std::string& action_, const std::string& path_, std::error_code code_)
        : Failure(action_ + " « " + path_ + " » : " + code_.message()), action(action_), path(path_), code(code_) {}
    std::string action;
    std::string path;
    std::error_code code;
};

// ------------------------------------------------------------------------------------------------------------------
// La caméra
// ------------------------------------------------------------------------------------------------------------------

struct CameraInfo {
    std::string name;   // le nom que le système lui donne : « Integrated Webcam », « HD Pro Webcam C920 »
    std::string id;     // ce qui la désigne sans ambiguïté : le lien symbolique de Windows, « /dev/video0 » sous Linux
};

// Les caméras branchées, dans l'ordre du système. Une liste vide si aucune ; Unsupported hors de Windows et de Linux.
std::vector<CameraInfo> listCameras();

// Ce que la caméra envoie : sa taille, sa cadence, et son format (« MJPG », « YUY2 », « NV12 »…).
struct CameraFormat {
    int width = 0;
    int height = 0;
    double fps = 0;
    std::string pixel;
};

class Camera {
public:
    virtual ~Camera() = default;
    // Une image plus récente que la dernière rendue : attend au plus timeoutMs millisecondes, et rend faux si rien
    // n'est venu. number compte les images reçues depuis l'ouverture (la première est 1), seconds le temps écoulé depuis
    // l'ouverture quand elle est arrivée, skipped les images arrivées et remplacées depuis la dernière lecture. Une
    // caméra débranchée ou en panne lève Failure.
    virtual bool next(Raster& image, std::int64_t& number, double& seconds, std::int64_t& skipped, int timeoutMs) = 0;
    virtual CameraInfo info() const = 0;
    virtual CameraFormat format() const = 0;
    virtual std::int64_t received() const = 0;   // les images reçues depuis l'ouverture
    // Arrête la capture et rend la caméra au système. Sans effet la seconde fois ; le destructeur le fait aussi.
    virtual void close() = 0;
};

// Ouvre une caméra : « » la première ; un numéro (« 0 », « 1 ») dans l'ordre de listCameras ; sinon son identifiant,
// ou une partie de son nom, sans souci de la casse. width, height et fps à 0 laissent la caméra choisir (sa plus grande
// taille, sa plus haute cadence à cette taille) ; sinon le format le plus proche qu'elle offre. Failure si aucune ne
// répond à ce nom, ou si elle est déjà prise par un autre programme.
std::unique_ptr<Camera> openCamera(const std::string& which, int width, int height, double fps);

// ------------------------------------------------------------------------------------------------------------------
// Les fichiers vidéo
// ------------------------------------------------------------------------------------------------------------------

// Une vidéo qu'on écrit : un AVI en MJPEG. La première image fixe la taille ; les suivantes doivent l'avoir.
class VideoWriter {
public:
    virtual ~VideoWriter() = default;
    virtual void add(const Raster& image) = 0;
    virtual std::int64_t frames() const = 0;
    virtual int width() const = 0;    // 0 avant la première image
    virtual int height() const = 0;
    virtual double fps() const = 0;
    // Écrit les index et les tailles : le fichier est alors complet. Sans effet la seconde fois ; le destructeur le fait
    // aussi, sans lever d'erreur.
    virtual void close() = 0;
};

// Crée (ou remplace) un AVI en MJPEG : fps de 0,01 à 1000 images par seconde, la qualité de 1 à 100.
std::unique_ptr<VideoWriter> createVideo(const std::string& path, double fps, int quality);

// Une vidéo qu'on lit.
class VideoReader {
public:
    virtual ~VideoReader() = default;
    virtual int width() const = 0;
    virtual int height() const = 0;
    virtual double fps() const = 0;
    virtual std::int64_t frames() const = 0;   // le nombre d'images (estimé d'après la durée pour un MP4)
    virtual double duration() const = 0;       // en secondes
    virtual std::string codec() const = 0;     // « MJPG », « RVB 24 bits », « H264 »…
    // L'image index (depuis 0), ou la suivante si index < 0 ; faux après la dernière. number reçoit le rang de l'image rendue.
    virtual bool read(std::int64_t index, Raster& image, std::int64_t& number) = 0;
    virtual void close() = 0;
};

// Ouvre une vidéo : un AVI en MJPEG ou non compressé partout ; sous Windows, tout ce que Media Foundation lit.
std::unique_ptr<VideoReader> openVideo(const std::string& path);

namespace detail {
#if defined(__linux__) && !defined(_WIN32)
// Où chercher les caméras sous Linux : « /dev », que les essais remplacent par un dossier à eux.
extern const char* gDeviceDirectory;
#endif
// L'AVI seul (video_avi.cpp) : nul si le fichier n'est pas un AVI que Filaire lit lui-même (codec non pris en charge :
// unsupported reçoit alors son nom) ; Failure ou FileFailure s'il est abîmé ou illisible.
std::unique_ptr<VideoReader> openAvi(const std::string& path, std::string& unsupported);
// Un chemin UTF-8 ouvert en binaire (_wfopen sous Windows) ; nul en cas d'échec, errno dit pourquoi.
std::FILE* openFile(const std::string& path, const char* mode);
}  // namespace detail

}  // namespace fl::vid
