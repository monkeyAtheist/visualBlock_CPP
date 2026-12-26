// fl_video.h — la caméra et les vidéos des programmes générés par Filaire (famille Vidéo, 0.51).
// En-tête seul, C++17. La caméra est dans video_transport.cpp (V4L2 sous Linux, Media Foundation sous Windows), l'AVI dans
// video_avi.cpp (video_transport.h) : copiés avec lui dans build/gen, et compilés avec le programme quand un VI se sert
// d'une caméra ou d'une vidéo. Une image de la caméra ou d'une vidéo est une image de la famille Image (fl_image.h).
//
// Une caméra, une vidéo sont des références, comme une liaison : leurs copies désignent la même ; « Fermer » la ferme
// pour toutes, et elle se ferme d'elle-même quand plus rien ne s'en sert (une vidéo qu'on écrit est alors complète).
//
// Les erreurs d'un bloc Vidéo ont le code −16 (kVideoError) : aucune caméra, une caméra prise ou débranchée, un format
// que Filaire ne lit pas, une vidéo abîmée. Ouvrir, lire ou écrire le fichier lui-même (introuvable, accès refusé, disque
// plein) lève l'erreur des fichiers, −3, comme les autres blocs de fichiers.
#pragma once

#include <algorithm>
#include <cstdint>
#include <memory>
#include <mutex>
#include <new>
#include <string>
#include <utility>
#include <vector>

#include "fl_files.h"
#include "fl_image.h"
#include "fl_runtime.h"
#include "video_transport.h"

namespace flrt {

// Code des erreurs de vidéo.
constexpr int32_t kVideoError = -16;

namespace video_detail {
struct CameraState;
struct VideoState;
}  // namespace video_detail

class Camera {
public:
    std::shared_ptr<video_detail::CameraState> state;   // nul : jamais ouverte
};

class Video {
public:
    std::shared_ptr<video_detail::VideoState> state;    // nul : jamais créée ni ouverte
};

namespace video_detail {

inline std::string origin(const char* where) { return where ? where : ""; }

[[noreturn]] inline void fail(const std::string& what, const char* where) { throw Error(kVideoError, what, origin(where)); }

// Ce que refusent la caméra et les vidéos, sous le code −16 ; le fichier lui-même, sous le code −3.
template <typename F>
inline auto guard(const char* where, F&& f) -> decltype(f())
{
    try {
        return f();
    } catch (const fl::vid::FileFailure& e) {
        file_failure(e.action, e.path, e.code, where);
    } catch (const fl::vid::Failure& e) {
        fail(e.what(), where);
    } catch (const fl::img::Failure& e) {
        fail(e.what(), where);
    } catch (const std::bad_alloc&) {
        fail("pas assez de mémoire pour ces images", where);
    }
}

struct CameraState {
    std::mutex m;
    std::shared_ptr<fl::vid::Camera> camera;   // nul une fois fermée ; une lecture en cours garde la sienne
    fl::vid::CameraInfo info;
};

struct VideoState {
    std::mutex m;
    std::string path;
    std::unique_ptr<fl::vid::VideoWriter> writer;   // une vidéo qu'on écrit
    std::unique_ptr<fl::vid::VideoReader> reader;   // une vidéo qu'on lit
    bool closed = false;
};

inline constexpr const char* kNoCamera = "aucune caméra sur ce fil : « Ouvrir une caméra » en ouvre une";
inline constexpr const char* kNoVideo = "aucune vidéo sur ce fil : « Créer une vidéo » ou « Ouvrir une vidéo » en ouvre une";

// La caméra d'un fil, ouverte : gardée le temps du bloc, même si une autre tâche la ferme entre-temps.
inline std::shared_ptr<fl::vid::Camera> live(const Camera& c, const char* where)
{
    if (!c.state) fail(kNoCamera, where);
    std::lock_guard<std::mutex> lock(c.state->m);
    if (!c.state->camera) fail("la caméra « " + c.state->info.name + " » est fermée : « Ouvrir une caméra » la rouvre", where);
    return c.state->camera;
}

// La vidéo d'un fil ; le verrou de son état est à prendre ensuite, puis opened() à appeler sous lui.
inline VideoState& state(const Video& v, const char* where)
{
    if (!v.state) fail(kNoVideo, where);
    return *v.state;
}

inline void opened(const VideoState& s, const char* where)
{
    if (s.closed) fail("la vidéo « " + s.path + " » est fermée", where);
}

}  // namespace video_detail

inline std::string to_string(const Camera& c)
{
    if (!c.state) return "caméra non ouverte";
    std::lock_guard<std::mutex> lock(c.state->m);
    return "caméra « " + c.state->info.name + " »" + (c.state->camera ? std::string() : ", fermée");
}

inline std::string to_string(const Video& v)
{
    if (!v.state) return "vidéo non ouverte";
    std::lock_guard<std::mutex> lock(v.state->m);
    return "vidéo « " + v.state->path + " »" + (v.state->closed ? ", fermée" : v.state->writer ? ", en écriture" : ", en lecture");
}

// ------------------------------------------------------------------------------------------------------------------
// La caméra
// ------------------------------------------------------------------------------------------------------------------

// « Lister les caméras » : leurs noms et ce qui les désigne, dans l'ordre du système.
inline void video_cameras(std::vector<std::string>& names, std::vector<std::string>& ids, const char* where)
{
    const std::vector<fl::vid::CameraInfo> all = video_detail::guard(where, [] { return fl::vid::listCameras(); });
    names.clear();
    ids.clear();
    for (const fl::vid::CameraInfo& c : all) {
        names.push_back(c.name);
        ids.push_back(c.id);
    }
}

// « Ouvrir une caméra » : « » la première, un numéro, son identifiant ou une partie de son nom ; une taille et une
// cadence (0 : celles de la caméra).
inline Camera camera_open(const std::string& which, int32_t width, int32_t height, double fps, const char* where)
{
    Camera c;
    c.state = std::make_shared<video_detail::CameraState>();
    c.state->camera = video_detail::guard(where, [&] { return fl::vid::openCamera(which, width, height, fps); });
    c.state->info = c.state->camera->info();
    return c;
}

// « Lire l'image de la caméra » : une image plus récente que la dernière lue, attendue au plus timeout ms (−1 : sans fin).
// Faute d'image à temps, l'image vide et « délai dépassé ? » vrai. Dans une tâche priée de s'arrêter, l'attente tourne court.
inline Image camera_read(const Camera& c, int32_t timeout, int32_t& number, double& seconds, int32_t& skipped, bool& timedOut, const char* where)
{
    const std::shared_ptr<fl::vid::Camera> held = video_detail::live(c, where);
    fl::vid::Camera& cam = *held;
    const auto start = std::chrono::steady_clock::now();
    timedOut = false;
    for (;;) {
        int slice = 50;
        if (timeout >= 0) {
            const auto spent = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - start).count();
            slice = static_cast<int>(std::max<long long>(0, std::min<long long>(50, timeout - spent)));
        }
        fl::img::Raster r;
        std::int64_t n = 0, lost = 0;
        double when = 0;
        if (video_detail::guard(where, [&] { return cam.next(r, n, when, lost, slice); })) {
            number = static_cast<int32_t>(std::min<std::int64_t>(n, 2147483647));
            seconds = when;
            skipped = static_cast<int32_t>(std::min<std::int64_t>(lost, 2147483647));
            return Image(std::move(r));
        }
        const auto spent = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - start).count();
        if ((timeout >= 0 && spent >= timeout) || stop_requested()) {
            timedOut = true;
            number = static_cast<int32_t>(std::min<std::int64_t>(cam.received(), 2147483647));
            seconds = 0;
            skipped = 0;
            return Image();
        }
    }
}

// « Propriétés de la caméra » : son nom, ce qu'elle envoie, et les images reçues depuis son ouverture.
inline void camera_info(const Camera& c, std::string& name, int32_t& width, int32_t& height, double& fps, std::string& format, int32_t& received,
                        const char* where)
{
    const std::shared_ptr<fl::vid::Camera> cam = video_detail::live(c, where);
    const fl::vid::CameraFormat f = cam->format();
    name = cam->info().name;
    width = f.width;
    height = f.height;
    fps = f.fps;
    format = f.pixel;
    received = static_cast<int32_t>(std::min<std::int64_t>(cam->received(), 2147483647));
}

// « Fermer la caméra » : pour toutes ses copies ; elle est rendue au système. Fermer une caméra fermée ne fait rien.
inline void camera_close(const Camera& c)
{
    if (!c.state) return;
    std::shared_ptr<fl::vid::Camera> cam;
    {
        std::lock_guard<std::mutex> lock(c.state->m);
        cam = std::move(c.state->camera);
    }
    if (cam) cam->close();   // une lecture en cours dans une autre tâche l'apprend, et lève l'erreur
}

// ------------------------------------------------------------------------------------------------------------------
// Les fichiers vidéo
// ------------------------------------------------------------------------------------------------------------------

// « Créer une vidéo » : un AVI en MJPEG, à cette cadence et cette qualité ; un fichier qui existe est remplacé.
inline Video video_create(const std::string& path, double fps, int32_t quality, const char* where)
{
    Video v;
    v.state = std::make_shared<video_detail::VideoState>();
    v.state->path = path;
    v.state->writer = video_detail::guard(where, [&] { return fl::vid::createVideo(path, fps, quality); });
    return v;
}

// « Ajouter une image » à une vidéo qu'on écrit ; rend le nombre d'images écrites.
inline int32_t video_write(const Video& v, const Image& image, const char* where)
{
    video_detail::VideoState& s = video_detail::state(v, where);
    std::lock_guard<std::mutex> lock(s.m);
    video_detail::opened(s, where);
    if (!s.writer) video_detail::fail("la vidéo « " + s.path + " » est ouverte en lecture : « Créer une vidéo » en écrit une", where);
    const fl::img::Raster& r = image_detail::pixels(image, where);
    video_detail::guard(where, [&] { s.writer->add(r); });
    return static_cast<int32_t>(std::min<std::int64_t>(s.writer->frames(), 2147483647));
}

// « Ouvrir une vidéo » : un AVI en MJPEG ou non compressé partout ; sous Windows, tout ce que Windows sait lire.
inline Video video_open(const std::string& path, const char* where)
{
    Video v;
    v.state = std::make_shared<video_detail::VideoState>();
    v.state->path = path;
    v.state->reader = video_detail::guard(where, [&] { return fl::vid::openVideo(path); });
    return v;
}

// « Lire une image de la vidéo » : l'image de ce rang (depuis 0), ou la suivante (−1). Après la dernière, l'image vide et
// « fin ? » vrai.
inline Image video_read(const Video& v, int32_t index, int32_t& number, bool& end, const char* where)
{
    video_detail::VideoState& s = video_detail::state(v, where);
    std::lock_guard<std::mutex> lock(s.m);
    video_detail::opened(s, where);
    if (!s.reader) video_detail::fail("la vidéo « " + s.path + " » est en cours d'écriture : fermez-la, puis « Ouvrir une vidéo »", where);
    fl::img::Raster r;
    std::int64_t n = -1;
    const bool got = video_detail::guard(where, [&] { return s.reader->read(index, r, n); });
    end = !got;
    number = got ? static_cast<int32_t>(std::min<std::int64_t>(n, 2147483647)) : -1;
    return got ? Image(std::move(r)) : Image();
}

// « Propriétés de la vidéo » : sa taille, sa cadence, son nombre d'images, sa durée et son codec.
inline void video_info(const Video& v, int32_t& width, int32_t& height, double& fps, int32_t& frames, double& duration, std::string& codec,
                       const char* where)
{
    video_detail::VideoState& s = video_detail::state(v, where);
    std::lock_guard<std::mutex> lock(s.m);
    video_detail::opened(s, where);
    if (s.writer) {
        width = s.writer->width();
        height = s.writer->height();
        fps = s.writer->fps();
        frames = static_cast<int32_t>(std::min<std::int64_t>(s.writer->frames(), 2147483647));
        duration = fps > 0 ? double(s.writer->frames()) / fps : 0.0;
        codec = "MJPG";
        return;
    }
    width = s.reader->width();
    height = s.reader->height();
    fps = s.reader->fps();
    frames = static_cast<int32_t>(std::min<std::int64_t>(s.reader->frames(), 2147483647));
    duration = s.reader->duration();
    codec = s.reader->codec();
}

// « Fermer la vidéo » : pour toutes ses copies. Une vidéo qu'on écrit reçoit ses index et devient complète. Fermer une vidéo
// fermée ne fait rien.
// « Fermer la vidéo » rend son chemin, comme « Fermer le fichier » : de quoi la rouvrir une fois écrite, le fil
// ordonnant les deux.
inline std::string video_close(const Video& v, const char* where)
{
    if (!v.state) return std::string();
    std::lock_guard<std::mutex> lock(v.state->m);
    if (v.state->closed) return v.state->path;
    v.state->closed = true;
    std::unique_ptr<fl::vid::VideoWriter> writer = std::move(v.state->writer);
    std::unique_ptr<fl::vid::VideoReader> reader = std::move(v.state->reader);
    if (reader) reader->close();
    if (writer) video_detail::guard(where, [&] { writer->close(); });
    return v.state->path;
}

}  // namespace flrt
