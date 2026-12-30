// video_transport.cpp — la caméra d'un programme, et les vidéos que Windows sait lire (Filaire 0.51). Voir video_transport.h.
//
// Sous Linux : V4L2 (les périphériques /dev/video*), en mémoire partagée avec le pilote ; les images arrivent en YUYV,
// UYVY, NV12, YUV 4:2:0, MJPEG, RVB, BVR ou gris, et deviennent du RVBA.
// Sous Windows : Media Foundation, cherché à la demande dans mfplat.dll, mf.dll et mfreadwrite.dll (rien à lier ; une
// édition N de Windows sans le Media Feature Pack n'en a pas, et l'erreur le dit). Ses interfaces COM sont déclarées
// ici, dans l'ordre de leurs méthodes : le programme ne dépend ni des en-têtes de Media Foundation, ni de mfuuid.lib.
// Le Source Reader donne des images en RGB32 (ses conversions activées), d'une caméra ou d'un fichier.
// Une caméra ouverte a son fil, qui reçoit les images et garde la dernière ; un fichier lu par Media Foundation a le
// sien, où vivent ses objets COM.
#if defined(_WIN32) && (!defined(_WIN32_WINNT) || _WIN32_WINNT < 0x0601)
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif

#include "video_transport.h"

// Windows d'abord : un essai de la branche Windows sous Linux définit _WIN32, et __linux__ le reste.
#if defined(_WIN32)
#define FL_VID_WINDOWS 1
#elif defined(__linux__)
#define FL_VID_V4L2 1
#endif

#include <algorithm>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <exception>
#include <filesystem>
#include <functional>
#include <future>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#if defined(FL_VID_WINDOWS)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#elif defined(FL_VID_V4L2)
#include <dirent.h>
#include <fcntl.h>
#include <linux/videodev2.h>
#include <poll.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>
#endif

namespace fl::vid {

#if defined(FL_VID_V4L2)
namespace detail {
// Où chercher les caméras : /dev, que les essais remplacent par un dossier à eux.
const char* gDeviceDirectory = "/dev";
}  // namespace detail
#endif

namespace {

[[noreturn]] void fail(const std::string& message) { throw Failure(message); }

std::string lowerAscii(std::string s)
{
    for (char& c : s)
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    return s;
}

// ------------------------------------------------------------------------------------------------------------------
// La dernière image d'une caméra, et ceux qui l'attendent
// ------------------------------------------------------------------------------------------------------------------

class Grabber : public Camera {
public:
    bool next(Raster& image, std::int64_t& number, double& seconds, std::int64_t& skipped, int timeoutMs) override
    {
        std::unique_lock<std::mutex> lock(m_);
        const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(timeoutMs < 0 ? 0 : timeoutMs);
        while (count_ == read_ && error_.empty() && !closed_) {
            if (cv_.wait_until(lock, deadline) == std::cv_status::timeout && count_ == read_) return false;
        }
        if (count_ == read_) {
            if (closed_) fail("la caméra « " + info_.name + " » est fermée : « Ouvrir une caméra » la rouvre");
            fail(error_);
        }
        image = latest_;
        number = count_;
        seconds = when_;
        skipped = count_ - read_ - 1;
        read_ = count_;
        return true;
    }
    CameraInfo info() const override { return info_; }
    CameraFormat format() const override
    {
        std::lock_guard<std::mutex> lock(m_);
        return format_;
    }
    std::int64_t received() const override
    {
        std::lock_guard<std::mutex> lock(m_);
        return count_;
    }

protected:
    // Une image de plus : elle remplace la dernière, dont le tampon revient au fil de capture (work).
    void deliver(Raster& work)
    {
        const double when = std::chrono::duration<double>(std::chrono::steady_clock::now() - start_).count();
        {
            std::lock_guard<std::mutex> lock(m_);
            std::swap(latest_, work);
            ++count_;
            when_ = when;
        }
        cv_.notify_all();
    }
    // La caméra ne répond plus : qui attend une image l'apprend.
    void broken(const std::string& message)
    {
        {
            std::lock_guard<std::mutex> lock(m_);
            if (error_.empty()) error_ = message;
        }
        cv_.notify_all();
    }
    void markClosed()
    {
        {
            std::lock_guard<std::mutex> lock(m_);
            closed_ = true;
        }
        cv_.notify_all();
    }
    void setFormat(const CameraFormat& f)
    {
        std::lock_guard<std::mutex> lock(m_);
        format_ = f;
    }

    CameraInfo info_;
    const std::chrono::steady_clock::time_point start_ = std::chrono::steady_clock::now();

private:
    mutable std::mutex m_;
    std::condition_variable cv_;
    Raster latest_;
    CameraFormat format_;
    std::int64_t count_ = 0, read_ = 0;
    double when_ = 0;
    std::string error_;
    bool closed_ = false;
};

// La caméra que désigne which, parmi celles du système.
CameraInfo resolve(const std::string& which, const std::vector<CameraInfo>& all)
{
    if (all.empty()) fail("aucune caméra n'est branchée (« Lister les caméras » rend une liste vide)");
    if (which.empty()) return all.front();
    if (which.size() <= 3 && std::all_of(which.begin(), which.end(), [](char c) { return c >= '0' && c <= '9'; })) {
        const std::size_t n = static_cast<std::size_t>(std::stoi(which));
        if (n >= all.size())
            fail("pas de caméra n° " + which + " : " + std::to_string(all.size()) + (all.size() > 1 ? " caméras, numérotées" : " caméra, numérotée") +
                 " depuis 0");
        return all[n];
    }
    for (const CameraInfo& c : all)
        if (c.id == which) return c;
    const std::string wanted = lowerAscii(which);
    for (const CameraInfo& c : all)
        if (lowerAscii(c.name).find(wanted) != std::string::npos) return c;
    std::string names;
    for (const CameraInfo& c : all) names += (names.empty() ? "« " : ", « ") + c.name + " »";
    fail("aucune caméra ne s'appelle « " + which + " » : " + names);
}

// ------------------------------------------------------------------------------------------------------------------
// Les conversions vers le RVBA
// ------------------------------------------------------------------------------------------------------------------

#if defined(FL_VID_V4L2)
inline std::uint8_t clamp255(int v) { return static_cast<std::uint8_t>(v < 0 ? 0 : (v > 255 ? 255 : v)); }

// YCbCr de la vidéo (BT.601, de 16 à 235) vers le RVB, en entiers.
inline void yuv(int y, int u, int v, std::uint8_t* out)
{
    const int c = (y - 16) * 298, d = u - 128, e = v - 128;
    out[0] = clamp255((c + 409 * e + 128) / 256);
    out[1] = clamp255((c - 100 * d - 208 * e + 128) / 256);
    out[2] = clamp255((c + 516 * d + 128) / 256);
    out[3] = 255;
}
#endif

void prepare(Raster& out, int w, int h)
{
    out.width = w;
    out.height = h;
    out.rgba.resize(static_cast<std::size_t>(w) * static_cast<std::size_t>(h) * 4);
}

#if defined(FL_VID_V4L2)
// YUYV (Y0 U Y1 V) ou UYVY (U Y0 V Y1) : deux pixels sur quatre octets. (Sous Windows, Media Foundation convertit.)
void fromYuyv(const std::uint8_t* src, std::size_t stride, int w, int h, bool uyvy, Raster& out)
{
    prepare(out, w, h);
    for (int y = 0; y < h; ++y) {
        const std::uint8_t* s = src + stride * static_cast<std::size_t>(y);
        std::uint8_t* d = &out.rgba[static_cast<std::size_t>(y) * static_cast<std::size_t>(w) * 4];
        for (int x = 0; x + 1 < w; x += 2, s += 4, d += 8) {
            const int y0 = uyvy ? s[1] : s[0], u = uyvy ? s[0] : s[1], y1 = uyvy ? s[3] : s[2], v = uyvy ? s[2] : s[3];
            yuv(y0, u, v, d);
            yuv(y1, u, v, d + 4);
        }
        if (w & 1) yuv(uyvy ? s[1] : s[0], uyvy ? s[0] : s[1], uyvy ? s[2] : s[3], d);
    }
}

// NV12 (le plan Y, puis U et V entrelacés à demi-résolution) ou YUV 4:2:0 en trois plans (I420).
void fromPlanar(const std::uint8_t* src, std::size_t stride, int w, int h, bool nv12, Raster& out)
{
    prepare(out, w, h);
    const std::uint8_t* yPlane = src;
    const std::uint8_t* uvPlane = src + stride * static_cast<std::size_t>(h);
    const std::size_t half = stride / 2;
    const std::uint8_t* vPlane = uvPlane + half * static_cast<std::size_t>((h + 1) / 2);
    for (int y = 0; y < h; ++y) {
        std::uint8_t* d = &out.rgba[static_cast<std::size_t>(y) * static_cast<std::size_t>(w) * 4];
        for (int x = 0; x < w; ++x, d += 4) {
            const int Y = yPlane[stride * static_cast<std::size_t>(y) + static_cast<std::size_t>(x)];
            int u, v;
            if (nv12) {
                const std::uint8_t* c = uvPlane + stride * static_cast<std::size_t>(y / 2) + static_cast<std::size_t>(x / 2) * 2;
                u = c[0];
                v = c[1];
            } else {
                u = uvPlane[half * static_cast<std::size_t>(y / 2) + static_cast<std::size_t>(x / 2)];
                v = vPlane[half * static_cast<std::size_t>(y / 2) + static_cast<std::size_t>(x / 2)];
            }
            yuv(Y, u, v, d);
        }
    }
}
#endif

// RVB ou BVR sur trois octets, gris sur un, BVRX sur quatre (une ligne de rang y commence en row(y)).
template <class Row>
void fromPacked(Row row, int w, int h, int bytes, bool bgr, Raster& out)
{
    prepare(out, w, h);
    for (int y = 0; y < h; ++y) {
        const std::uint8_t* s = row(y);
        std::uint8_t* d = &out.rgba[static_cast<std::size_t>(y) * static_cast<std::size_t>(w) * 4];
        for (int x = 0; x < w; ++x, s += bytes, d += 4) {
            if (bytes == 1) {
                d[0] = d[1] = d[2] = s[0];
            } else {
                d[0] = bgr ? s[2] : s[0];
                d[1] = s[1];
                d[2] = bgr ? s[0] : s[2];
            }
            d[3] = 255;
        }
    }
}

#if defined(FL_VID_V4L2)
// ------------------------------------------------------------------------------------------------------------------
// Linux : V4L2
// ------------------------------------------------------------------------------------------------------------------

int xioctl(int fd, unsigned long request, void* arg)
{
    int r;
    do {
        r = ::ioctl(fd, request, arg);
    } while (r == -1 && errno == EINTR);
    return r;
}

std::string pixelName(std::uint32_t f)
{
    std::string s;
    for (int i = 0; i < 4; ++i) {
        const char c = static_cast<char>((f >> (8 * i)) & 0xFF);
        if (c > ' ' && c < 127) s += c;
    }
    return s;
}

// Le rang d'un format dans nos préférences (les formats non compressés d'abord) ; −1 si Filaire ne le lit pas.
int rankOf(std::uint32_t pixel)
{
    switch (pixel) {
        case V4L2_PIX_FMT_YUYV: return 0;
        case V4L2_PIX_FMT_UYVY: return 1;
        case V4L2_PIX_FMT_NV12: return 2;
        case V4L2_PIX_FMT_YUV420: return 3;
        case V4L2_PIX_FMT_MJPEG: return 4;
        case V4L2_PIX_FMT_JPEG: return 5;
        case V4L2_PIX_FMT_RGB24: return 6;
        case V4L2_PIX_FMT_BGR24: return 7;
        case V4L2_PIX_FMT_GREY: return 8;
        default: return -1;
    }
}

std::string cardName(const v4l2_capability& cap)
{
    const char* card = reinterpret_cast<const char*>(cap.card);
    return std::string(card, strnlen(card, sizeof cap.card));
}

std::uint32_t deviceCaps(const v4l2_capability& cap) { return (cap.capabilities & V4L2_CAP_DEVICE_CAPS) ? cap.device_caps : cap.capabilities; }

// Le message d'un nœud que l'utilisateur n'a pas le droit d'ouvrir.
std::string denied(const std::string& path)
{
    return "accès refusé à « " + path + " » : l'utilisateur doit être du groupe « video » (sudo usermod -aG video $USER, puis une nouvelle session)";
}

// Le marqueur de fin d'une image JPEG (FF D9), qu'une image coupée en route n'a pas. Cherché depuis la fin : certaines
// caméras complètent leurs images d'octets quelconques.
bool hasEnd(const std::uint8_t* data, std::size_t size)
{
    for (std::size_t i = size; i >= 2; --i)
        if (data[i - 2] == 0xFF && data[i - 1] == 0xD9) return true;
    return false;
}

// Les nœuds videoN du dossier des périphériques, par numéro.
std::vector<std::string> videoNodes()
{
    std::vector<std::pair<int, std::string>> nodes;
    if (DIR* d = ::opendir(detail::gDeviceDirectory)) {
        while (dirent* e = ::readdir(d)) {
            const std::string name = e->d_name;
            if (name.size() <= 5 || name.compare(0, 5, "video") != 0) continue;
            if (!std::all_of(name.begin() + 5, name.end(), [](char c) { return c >= '0' && c <= '9'; }) || name.size() > 9) continue;
            nodes.push_back({std::stoi(name.substr(5)), std::string(detail::gDeviceDirectory) + "/" + name});
        }
        ::closedir(d);
    }
    std::sort(nodes.begin(), nodes.end());
    std::vector<std::string> out;
    for (auto& n : nodes) out.push_back(n.second);
    return out;
}

struct Mode {
    std::uint32_t pixel = 0;
    int width = 0, height = 0;
    std::uint32_t num = 0, den = 0;   // l'intervalle entre deux images, en secondes ; 0 : celui du pilote
    double fps() const { return num ? double(den) / double(num) : 0.0; }
};

// Les tailles qu'offre un format : discrètes, ou le plus grand, le plus petit et la demande, pas à pas.
std::vector<std::pair<int, int>> sizesOf(int fd, std::uint32_t pixel, int rw, int rh)
{
    std::vector<std::pair<int, int>> out;
    v4l2_frmsizeenum fs{};
    fs.index = 0;
    fs.pixel_format = pixel;
    if (xioctl(fd, VIDIOC_ENUM_FRAMESIZES, &fs) != 0) return out;
    if (fs.type == V4L2_FRMSIZE_TYPE_DISCRETE) {
        for (std::uint32_t i = 0; i < 256; ++i) {
            fs.index = i;
            if (xioctl(fd, VIDIOC_ENUM_FRAMESIZES, &fs) != 0 || fs.type != V4L2_FRMSIZE_TYPE_DISCRETE) break;
            out.push_back({static_cast<int>(fs.discrete.width), static_cast<int>(fs.discrete.height)});
        }
        return out;
    }
    const v4l2_frmsize_stepwise s = fs.stepwise;
    const auto snap = [](long v, std::uint32_t lo, std::uint32_t hi, std::uint32_t step) {
        long r = std::clamp<long>(v, lo, hi);
        if (step > 1) r = lo + (r - long(lo)) / long(step) * long(step);
        return static_cast<int>(r);
    };
    out.push_back({static_cast<int>(s.max_width), static_cast<int>(s.max_height)});
    out.push_back({static_cast<int>(s.min_width), static_cast<int>(s.min_height)});
    if (rw > 0 || rh > 0)
        out.push_back({snap(rw > 0 ? rw : long(s.max_width), s.min_width, s.max_width, s.step_width),
                       snap(rh > 0 ? rh : long(s.max_height), s.min_height, s.max_height, s.step_height)});
    return out;
}

// Les intervalles qu'offre une taille ; un mode à 0 si le pilote ne les dit pas.
void addModes(int fd, std::uint32_t pixel, int w, int h, double rf, std::vector<Mode>& modes)
{
    v4l2_frmivalenum fi{};
    fi.index = 0;
    fi.pixel_format = pixel;
    fi.width = static_cast<std::uint32_t>(w);
    fi.height = static_cast<std::uint32_t>(h);
    if (xioctl(fd, VIDIOC_ENUM_FRAMEINTERVALS, &fi) != 0) {
        modes.push_back({pixel, w, h, 0, 0});
        return;
    }
    if (fi.type == V4L2_FRMIVAL_TYPE_DISCRETE) {
        for (std::uint32_t i = 0; i < 256; ++i) {
            fi.index = i;
            if (xioctl(fd, VIDIOC_ENUM_FRAMEINTERVALS, &fi) != 0 || fi.type != V4L2_FRMIVAL_TYPE_DISCRETE) break;
            if (fi.discrete.numerator && fi.discrete.denominator) modes.push_back({pixel, w, h, fi.discrete.numerator, fi.discrete.denominator});
        }
        return;
    }
    // Un intervalle continu : le plus court, et celui qu'on demande s'il y entre.
    const v4l2_fract fast = fi.stepwise.min, slow = fi.stepwise.max;
    if (fast.numerator && fast.denominator) modes.push_back({pixel, w, h, fast.numerator, fast.denominator});
    if (rf > 0 && fast.numerator && slow.denominator) {
        const double lo = double(slow.denominator) / double(slow.numerator), hi = double(fast.denominator) / double(fast.numerator);
        if (rf >= lo && rf <= hi) modes.push_back({pixel, w, h, 1000, static_cast<std::uint32_t>(std::lround(rf * 1000))});
    }
}

// Le mode le plus proche de la demande : la taille d'abord, puis la cadence, puis nos préférences de format.
Mode choose(const std::vector<Mode>& modes, int rw, int rh, double rf)
{
    const Mode* best = nullptr;
    double bestSize = 0, bestFps = 0;
    int bestRank = 0;
    for (const Mode& m : modes) {
        const double size = (rw > 0 || rh > 0) ? (rw > 0 ? std::abs(m.width - rw) : 0) + (rh > 0 ? std::abs(m.height - rh) : 0) - 1e-9 * m.width * m.height
                                               : -double(m.width) * double(m.height);
        const double fps = m.num == 0 ? (rf > 0 ? 1e6 : 0.0) : (rf > 0 ? std::fabs(m.fps() - rf) : -m.fps());
        const int rank = rankOf(m.pixel);
        if (!best || size < bestSize - 1e-6 || (std::fabs(size - bestSize) <= 1e-6 && (fps < bestFps - 1e-6 || (std::fabs(fps - bestFps) <= 1e-6 && rank < bestRank)))) {
            best = &m;
            bestSize = size;
            bestFps = fps;
            bestRank = rank;
        }
    }
    return *best;
}

class V4l2Camera : public Grabber {
public:
    V4l2Camera(const CameraInfo& device, int rw, int rh, double rf)
    {
        info_ = device;
        fd_ = ::open(device.id.c_str(), O_RDWR | O_NONBLOCK | O_CLOEXEC);
        if (fd_ < 0) {
            const int e = errno;
            if (e == EBUSY) fail("la caméra « " + device.name + " » est déjà prise par un autre programme");
            if (e == EACCES || e == EPERM) fail(denied(device.id));
            fail("impossible d'ouvrir la caméra « " + device.name + " » (" + device.id + ") : " + std::strerror(e));
        }
        try {
            setup(rw, rh, rf);
        } catch (...) {
            release();
            throw;
        }
        thread_ = std::thread([this] { loop(); });
    }
    ~V4l2Camera() override { close(); }

    void close() override
    {
        if (fd_ < 0 && !thread_.joinable()) return;
        stop_ = true;
        if (thread_.joinable()) thread_.join();
        release();
        markClosed();
    }

private:
    struct Buffer {
        void* data = MAP_FAILED;
        std::size_t length = 0;
    };

    [[noreturn]] void failWith(const std::string& what)
    {
        fail("la caméra « " + info_.name + " » refuse " + what + " : " + std::strerror(errno));
    }

    void setup(int rw, int rh, double rf)
    {
        v4l2_capability cap{};
        if (xioctl(fd_, VIDIOC_QUERYCAP, &cap) != 0) failWith("de dire ce qu'elle sait faire");
        const std::uint32_t caps = deviceCaps(cap);
        if (!(caps & V4L2_CAP_VIDEO_CAPTURE)) fail("« " + info_.id + " » n'est pas une caméra");
        if (!(caps & V4L2_CAP_STREAMING)) fail("la caméra « " + info_.name + " » ne sait pas envoyer d'images en continu (streaming)");
        // Les modes qu'elle offre, dans les formats que Filaire lit.
        std::vector<Mode> modes;
        std::vector<std::string> others;
        for (std::uint32_t i = 0; i < 64; ++i) {
            v4l2_fmtdesc d{};
            d.index = i;
            d.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
            if (xioctl(fd_, VIDIOC_ENUM_FMT, &d) != 0) break;
            if (rankOf(d.pixelformat) < 0) {
                others.push_back(pixelName(d.pixelformat));
                continue;
            }
            std::vector<std::pair<int, int>> sizes = sizesOf(fd_, d.pixelformat, rw, rh);
            if (sizes.empty()) {   // le pilote ne dit pas ses tailles : la sienne, et celle qu'on demande
                v4l2_format cur{};
                cur.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
                if (xioctl(fd_, VIDIOC_G_FMT, &cur) == 0) sizes.push_back({static_cast<int>(cur.fmt.pix.width), static_cast<int>(cur.fmt.pix.height)});
                if (rw > 0 && rh > 0) sizes.push_back({rw, rh});
            }
            for (const auto& s : sizes) addModes(fd_, d.pixelformat, s.first, s.second, rf, modes);
        }
        if (modes.empty()) {
            std::string list;
            for (const std::string& o : others) list += (list.empty() ? "" : ", ") + o;
            fail("la caméra « " + info_.name + " » n'envoie aucun format que Filaire lit" + (list.empty() ? std::string() : " (" + list + ")"));
        }
        const Mode m = choose(modes, rw, rh, rf);
        v4l2_format fmt{};
        fmt.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
        fmt.fmt.pix.width = static_cast<std::uint32_t>(m.width);
        fmt.fmt.pix.height = static_cast<std::uint32_t>(m.height);
        fmt.fmt.pix.pixelformat = m.pixel;
        fmt.fmt.pix.field = V4L2_FIELD_ANY;
        if (xioctl(fd_, VIDIOC_S_FMT, &fmt) != 0) {
            if (errno == EBUSY) fail("la caméra « " + info_.name + " » est déjà prise par un autre programme");
            failWith("le format " + pixelName(m.pixel) + " " + std::to_string(m.width) + " × " + std::to_string(m.height));
        }
        pixel_ = fmt.fmt.pix.pixelformat;
        width_ = static_cast<int>(fmt.fmt.pix.width);
        height_ = static_cast<int>(fmt.fmt.pix.height);
        if (rankOf(pixel_) < 0) fail("la caméra « " + info_.name + " » impose le format " + pixelName(pixel_) + ", que Filaire ne lit pas");
        if (width_ <= 0 || height_ <= 0 || width_ > fl::img::kMaxSide || height_ > fl::img::kMaxSide)
            fail("la caméra « " + info_.name + " » annonce une taille impossible");
        // La longueur d'une ligne, au moins ce que demande le format (une largeur impaire comprise), et ce que pèse une
        // image entière : une image plus courte est sautée, jamais lue au-delà de son tampon.
        stride_ = fmt.fmt.pix.bytesperline;
        const std::size_t w = std::size_t(width_), h = std::size_t(height_), even = (w + 1) & ~std::size_t(1);
        const bool planar = pixel_ == V4L2_PIX_FMT_NV12 || pixel_ == V4L2_PIX_FMT_YUV420;
        const std::size_t minimum = pixel_ == V4L2_PIX_FMT_GREY ? w
                                    : (pixel_ == V4L2_PIX_FMT_RGB24 || pixel_ == V4L2_PIX_FMT_BGR24) ? w * 3
                                    : planar ? even
                                             : (w + 1) / 2 * 4;
        if (pixel_ != V4L2_PIX_FMT_MJPEG && pixel_ != V4L2_PIX_FMT_JPEG && stride_ < minimum) stride_ = static_cast<std::uint32_t>(minimum);
        if (planar && (stride_ & 1)) ++stride_;
        frameBytes_ = std::size_t(stride_) * h + (planar ? std::size_t(stride_) * ((h + 1) / 2) : 0);
        // La cadence, si la caméra la laisse choisir.
        double fps = m.fps();
        v4l2_streamparm parm{};
        parm.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
        if (xioctl(fd_, VIDIOC_G_PARM, &parm) == 0 && (parm.parm.capture.capability & V4L2_CAP_TIMEPERFRAME)) {
            if (m.num) {
                parm.parm.capture.timeperframe.numerator = m.num;
                parm.parm.capture.timeperframe.denominator = m.den;
                (void)xioctl(fd_, VIDIOC_S_PARM, &parm);
            }
            const v4l2_fract t = parm.parm.capture.timeperframe;
            if (t.numerator && t.denominator) fps = double(t.denominator) / double(t.numerator);
        }
        setFormat({width_, height_, fps, pixelName(pixel_)});
        // Les tampons partagés avec le pilote.
        v4l2_requestbuffers req{};
        req.count = 4;
        req.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
        req.memory = V4L2_MEMORY_MMAP;
        if (xioctl(fd_, VIDIOC_REQBUFS, &req) != 0) failWith("de partager ses tampons");
        if (req.count < 2) fail("la caméra « " + info_.name + " » n'a pas assez de mémoire pour ses images");
        requested_ = true;
        for (std::uint32_t i = 0; i < req.count; ++i) {
            v4l2_buffer b{};
            b.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
            b.memory = V4L2_MEMORY_MMAP;
            b.index = i;
            if (xioctl(fd_, VIDIOC_QUERYBUF, &b) != 0) failWith("de décrire ses tampons");
            Buffer buf;
            buf.length = b.length;
            buf.data = ::mmap(nullptr, b.length, PROT_READ | PROT_WRITE, MAP_SHARED, fd_, b.m.offset);
            if (buf.data == MAP_FAILED) failWith("de partager sa mémoire");
            buffers_.push_back(buf);
            if (xioctl(fd_, VIDIOC_QBUF, &b) != 0) failWith("un tampon");
        }
        v4l2_buf_type type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
        if (xioctl(fd_, VIDIOC_STREAMON, &type) != 0) {
            if (errno == EBUSY || errno == ENOSPC) fail("la caméra « " + info_.name + " » ne peut pas démarrer : prise par un autre programme, ou bande passante USB épuisée");
            failWith("de démarrer");
        }
        streaming_ = true;
    }

    void loop()
    {
        Raster work;
        while (!stop_) {
            pollfd p{};
            p.fd = fd_;
            p.events = POLLIN;
            const int r = ::poll(&p, 1, 100);
            if (r < 0 && errno == EINTR) continue;
            if (r < 0 || (p.revents & (POLLERR | POLLHUP | POLLNVAL))) {
                broken("la caméra « " + info_.name + " » ne répond plus : débranchée ?");
                return;
            }
            if (r == 0) continue;
            v4l2_buffer b{};
            b.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
            b.memory = V4L2_MEMORY_MMAP;
            if (xioctl(fd_, VIDIOC_DQBUF, &b) != 0) {
                if (errno == EAGAIN) continue;
                lost();
                return;
            }
            bool ok = false;
            if (b.index < buffers_.size() && !(b.flags & V4L2_BUF_FLAG_ERROR)) ok = convert(static_cast<const std::uint8_t*>(buffers_[b.index].data), std::min<std::size_t>(b.bytesused, buffers_[b.index].length), work);
            if (xioctl(fd_, VIDIOC_QBUF, &b) != 0) {
                lost();
                return;
            }
            if (ok) deliver(work);
        }
    }

    // Le pilote refuse un tampon : débranchée (ENODEV), ou en panne.
    void lost()
    {
        const int e = errno;
        broken("la caméra « " + info_.name + " » ne répond plus : " + (e == ENODEV || e == ENXIO ? std::string("débranchée ?") : std::strerror(e)));
    }

    // Une image du pilote en RVBA ; faux si elle est incomplète ou illisible (elle est alors sautée).
    bool convert(const std::uint8_t* data, std::size_t used, Raster& out)
    {
        const int w = width_, h = height_;
        const std::size_t stride = stride_;
        try {
            switch (pixel_) {
                case V4L2_PIX_FMT_MJPEG:
                case V4L2_PIX_FMT_JPEG: {
                    // Une image coupée en route (le bus USB saturé) : sautée, plutôt que rendue à moitié grise.
                    if (used < 4 || !hasEnd(data, used)) return false;
                    out = fl::img::decodeJpeg(data, used);
                    return out.width > 0;
                }
                case V4L2_PIX_FMT_YUYV:
                case V4L2_PIX_FMT_UYVY:
                    if (used < frameBytes_) return false;
                    fromYuyv(data, stride, w, h, pixel_ == V4L2_PIX_FMT_UYVY, out);
                    return true;
                case V4L2_PIX_FMT_NV12:
                case V4L2_PIX_FMT_YUV420:
                    if (used < frameBytes_) return false;
                    fromPlanar(data, stride, w, h, pixel_ == V4L2_PIX_FMT_NV12, out);
                    return true;
                default: {
                    const int bytes = pixel_ == V4L2_PIX_FMT_GREY ? 1 : 3;
                    if (used < frameBytes_) return false;
                    fromPacked([&](int y) { return data + stride * static_cast<std::size_t>(y); }, w, h, bytes, pixel_ == V4L2_PIX_FMT_BGR24, out);
                    return true;
                }
            }
        } catch (const fl::img::Failure&) {
            return false;   // une image MJPEG abîmée : la suivante viendra
        }
    }

    void release()
    {
        if (fd_ < 0) return;
        if (streaming_) {
            v4l2_buf_type type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
            (void)xioctl(fd_, VIDIOC_STREAMOFF, &type);
            streaming_ = false;
        }
        for (Buffer& b : buffers_)
            if (b.data != MAP_FAILED) ::munmap(b.data, b.length);
        buffers_.clear();
        if (requested_) {
            v4l2_requestbuffers req{};
            req.count = 0;
            req.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
            req.memory = V4L2_MEMORY_MMAP;
            (void)xioctl(fd_, VIDIOC_REQBUFS, &req);
            requested_ = false;
        }
        ::close(fd_);
        fd_ = -1;
    }

    int fd_ = -1;
    std::uint32_t pixel_ = 0;
    int width_ = 0, height_ = 0;
    std::uint32_t stride_ = 0;
    std::size_t frameBytes_ = 0;
    std::vector<Buffer> buffers_;
    bool requested_ = false, streaming_ = false;
    std::atomic<bool> stop_{false};
    std::thread thread_;
};

#elif defined(FL_VID_WINDOWS)
// ------------------------------------------------------------------------------------------------------------------
// Windows : Media Foundation
// ------------------------------------------------------------------------------------------------------------------

}  // namespace

// Les types de COM, tels que Windows les passe : un HRESULT, un DWORD, un ULONG ont 32 bits.
using Hr = std::int32_t;

struct Guid {
    std::uint32_t d1;
    std::uint16_t d2, d3;
    std::uint8_t d4[8];
};

// Un PROPVARIANT : 16 octets en 32 bits, 24 en 64 bits.
struct PropVariant {
    std::uint16_t vt = 0, r1 = 0, r2 = 0, r3 = 0;
    union {
        std::int64_t hVal;
        std::uint64_t uhVal;
        struct {
            void* a;
            void* b;
        } pad;
    } v{};
};
constexpr std::uint16_t kVtI8 = 20, kVtUi8 = 21;

// Les GUID de Media Foundation (mfapi.h, mfidl.h, mfreadwrite.h).
constexpr Guid kSourceType = {0xc60ac5fe, 0x252a, 0x478f, {0xa0, 0xef, 0xbc, 0x8f, 0xa5, 0xf7, 0xca, 0xd3}};
constexpr Guid kVidcap = {0x8ac3587a, 0x4ae7, 0x42d8, {0x99, 0xe0, 0x0a, 0x60, 0x13, 0xee, 0xf9, 0x0f}};
constexpr Guid kFriendlyName = {0x60d0e559, 0x52f8, 0x4fa2, {0xbb, 0xce, 0xac, 0xdb, 0x34, 0xa8, 0xec, 0x01}};
constexpr Guid kSymbolicLink = {0x58f0aad8, 0x22bf, 0x4f8a, {0xbb, 0x3d, 0xd2, 0xc4, 0x97, 0x8c, 0x6e, 0x2f}};
constexpr Guid kMajorType = {0x48eba18e, 0xf8c9, 0x4687, {0xbf, 0x11, 0x0a, 0x74, 0xc9, 0xf9, 0x6a, 0x8f}};
constexpr Guid kSubtype = {0xf7e34c9a, 0x42e8, 0x4714, {0xb7, 0x4b, 0xcb, 0x29, 0xd7, 0x2c, 0x35, 0xe5}};
constexpr Guid kFrameSize = {0x1652c33d, 0xd6b2, 0x4012, {0xb8, 0x34, 0x72, 0x03, 0x08, 0x49, 0xa3, 0x7d}};
constexpr Guid kFrameRate = {0xc459a2e8, 0x3d2c, 0x4e44, {0xb1, 0x32, 0xfe, 0xe5, 0x15, 0x6c, 0x7b, 0xb0}};
constexpr Guid kDefaultStride = {0x644b4e48, 0x1e02, 0x4516, {0xb0, 0xeb, 0xc0, 0x1c, 0xa9, 0xd4, 0x9a, 0xc6}};
constexpr Guid kVideo = {0x73646976, 0x0000, 0x0010, {0x80, 0x00, 0x00, 0xaa, 0x00, 0x38, 0x9b, 0x71}};
constexpr Guid kEnableVideoProcessing = {0xfb394f3d, 0xccf1, 0x42ee, {0xbb, 0xb3, 0xf9, 0xb8, 0x45, 0xd5, 0x68, 0x1d}};
constexpr Guid kDuration = {0x6c990d33, 0xbb8e, 0x477a, {0x85, 0x98, 0x0d, 0x5d, 0x96, 0xfc, 0xd8, 0x8a}};
constexpr Guid kIidMediaSource = {0x279a808d, 0xaec7, 0x40c8, {0x9c, 0x6b, 0xa6, 0xb4, 0x92, 0xc7, 0x8a, 0x66}};
constexpr Guid kIid2DBuffer = {0x7dc9d5f9, 0x9ed9, 0x44ec, {0x9b, 0xbf, 0x06, 0x00, 0xbb, 0x58, 0x9f, 0xbb}};
constexpr Guid kNull = {0, 0, 0, {0, 0, 0, 0, 0, 0, 0, 0}};
// Un format vidéo : son code dans le premier champ, le reste commun (MFVideoFormat_…).
constexpr Guid videoFormat(std::uint32_t code) { return {code, 0x0000, 0x0010, {0x80, 0x00, 0x00, 0xaa, 0x00, 0x38, 0x9b, 0x71}}; }
constexpr std::uint32_t kRgb32 = 0x16;   // D3DFMT_X8R8G8B8

constexpr std::uint32_t kFirstVideoStream = 0xFFFFFFFC, kAllStreams = 0xFFFFFFFE, kMediaSource = 0xFFFFFFFF;
constexpr std::uint32_t kFlagError = 0x1, kFlagEnd = 0x2, kFlagTypeChanged = 0x20;
constexpr Hr kNoMoreTypes = static_cast<Hr>(0xC00D36B9u);   // MF_E_NO_MORE_TYPES

// Les interfaces, méthode par méthode dans l'ordre de leur table (mfobjects.idl, mfidl.idl, mfreadwrite.idl).
// Elles restent hors de l'espace anonyme : le compilateur y verrait que rien, dans ce fichier, ne les réalise, et g++ -O2
// remplacerait leurs appels par celui d'une méthode qui n'existe pas (__cxa_pure_virtual) : le programme s'arrête au premier.
struct Unknown {
    virtual Hr __stdcall QueryInterface(const Guid& iid, void** out) = 0;
    virtual std::uint32_t __stdcall AddRef() = 0;
    virtual std::uint32_t __stdcall Release() = 0;
};

struct Attributes : Unknown {
    virtual Hr __stdcall GetItem(const Guid&, PropVariant*) = 0;
    virtual Hr __stdcall GetItemType(const Guid&, std::uint32_t*) = 0;
    virtual Hr __stdcall CompareItem(const Guid&, const PropVariant&, int*) = 0;
    virtual Hr __stdcall Compare(Attributes*, std::uint32_t, int*) = 0;
    virtual Hr __stdcall GetUINT32(const Guid&, std::uint32_t*) = 0;
    virtual Hr __stdcall GetUINT64(const Guid&, std::uint64_t*) = 0;
    virtual Hr __stdcall GetDouble(const Guid&, double*) = 0;
    virtual Hr __stdcall GetGUID(const Guid&, Guid*) = 0;
    virtual Hr __stdcall GetStringLength(const Guid&, std::uint32_t*) = 0;
    virtual Hr __stdcall GetString(const Guid&, wchar_t*, std::uint32_t, std::uint32_t*) = 0;
    virtual Hr __stdcall GetAllocatedString(const Guid&, wchar_t**, std::uint32_t*) = 0;
    virtual Hr __stdcall GetBlobSize(const Guid&, std::uint32_t*) = 0;
    virtual Hr __stdcall GetBlob(const Guid&, std::uint8_t*, std::uint32_t, std::uint32_t*) = 0;
    virtual Hr __stdcall GetAllocatedBlob(const Guid&, std::uint8_t**, std::uint32_t*) = 0;
    virtual Hr __stdcall GetUnknown(const Guid&, const Guid&, void**) = 0;
    virtual Hr __stdcall SetItem(const Guid&, const PropVariant&) = 0;
    virtual Hr __stdcall DeleteItem(const Guid&) = 0;
    virtual Hr __stdcall DeleteAllItems() = 0;
    virtual Hr __stdcall SetUINT32(const Guid&, std::uint32_t) = 0;
    virtual Hr __stdcall SetUINT64(const Guid&, std::uint64_t) = 0;
    virtual Hr __stdcall SetDouble(const Guid&, double) = 0;
    virtual Hr __stdcall SetGUID(const Guid&, const Guid&) = 0;
    virtual Hr __stdcall SetString(const Guid&, const wchar_t*) = 0;
    virtual Hr __stdcall SetBlob(const Guid&, const std::uint8_t*, std::uint32_t) = 0;
    virtual Hr __stdcall SetUnknown(const Guid&, Unknown*) = 0;
    virtual Hr __stdcall LockStore() = 0;
    virtual Hr __stdcall UnlockStore() = 0;
    virtual Hr __stdcall GetCount(std::uint32_t*) = 0;
    virtual Hr __stdcall GetItemByIndex(std::uint32_t, Guid*, PropVariant*) = 0;
    virtual Hr __stdcall CopyAllItems(Attributes*) = 0;
};

struct Activate : Attributes {
    virtual Hr __stdcall ActivateObject(const Guid& iid, void** out) = 0;
    virtual Hr __stdcall ShutdownObject() = 0;
    virtual Hr __stdcall DetachObject() = 0;
};

struct MediaSource : Unknown {   // IMFMediaSource, et IMFMediaEventGenerator d'abord
    virtual Hr __stdcall GetEvent(std::uint32_t, void**) = 0;
    virtual Hr __stdcall BeginGetEvent(void*, Unknown*) = 0;
    virtual Hr __stdcall EndGetEvent(void*, void**) = 0;
    virtual Hr __stdcall QueueEvent(std::uint32_t, const Guid&, Hr, const PropVariant*) = 0;
    virtual Hr __stdcall GetCharacteristics(std::uint32_t*) = 0;
    virtual Hr __stdcall CreatePresentationDescriptor(void**) = 0;
    virtual Hr __stdcall Start(void*, const Guid*, const PropVariant*) = 0;
    virtual Hr __stdcall Stop() = 0;
    virtual Hr __stdcall Pause() = 0;
    virtual Hr __stdcall Shutdown() = 0;
};

struct MediaBuffer : Unknown {
    virtual Hr __stdcall Lock(std::uint8_t**, std::uint32_t*, std::uint32_t*) = 0;
    virtual Hr __stdcall Unlock() = 0;
    virtual Hr __stdcall GetCurrentLength(std::uint32_t*) = 0;
    virtual Hr __stdcall SetCurrentLength(std::uint32_t) = 0;
    virtual Hr __stdcall GetMaxLength(std::uint32_t*) = 0;
};

struct Buffer2D : Unknown {
    virtual Hr __stdcall Lock2D(std::uint8_t**, std::int32_t*) = 0;
    virtual Hr __stdcall Unlock2D() = 0;
    virtual Hr __stdcall GetScanline0AndPitch(std::uint8_t**, std::int32_t*) = 0;
    virtual Hr __stdcall IsContiguousFormat(int*) = 0;
    virtual Hr __stdcall GetContiguousLength(std::uint32_t*) = 0;
    virtual Hr __stdcall ContiguousCopyTo(std::uint8_t*, std::uint32_t) = 0;
    virtual Hr __stdcall ContiguousCopyFrom(const std::uint8_t*, std::uint32_t) = 0;
};

struct Sample : Attributes {
    virtual Hr __stdcall GetSampleFlags(std::uint32_t*) = 0;
    virtual Hr __stdcall SetSampleFlags(std::uint32_t) = 0;
    virtual Hr __stdcall GetSampleTime(std::int64_t*) = 0;
    virtual Hr __stdcall SetSampleTime(std::int64_t) = 0;
    virtual Hr __stdcall GetSampleDuration(std::int64_t*) = 0;
    virtual Hr __stdcall SetSampleDuration(std::int64_t) = 0;
    virtual Hr __stdcall GetBufferCount(std::uint32_t*) = 0;
    virtual Hr __stdcall GetBufferByIndex(std::uint32_t, MediaBuffer**) = 0;
    virtual Hr __stdcall ConvertToContiguousBuffer(MediaBuffer**) = 0;
    virtual Hr __stdcall AddBuffer(MediaBuffer*) = 0;
    virtual Hr __stdcall RemoveBufferByIndex(std::uint32_t) = 0;
    virtual Hr __stdcall RemoveAllBuffers() = 0;
    virtual Hr __stdcall GetTotalLength(std::uint32_t*) = 0;
    virtual Hr __stdcall CopyToBuffer(MediaBuffer*) = 0;
};

struct SourceReader : Unknown {
    virtual Hr __stdcall GetStreamSelection(std::uint32_t, int*) = 0;
    virtual Hr __stdcall SetStreamSelection(std::uint32_t, int) = 0;
    virtual Hr __stdcall GetNativeMediaType(std::uint32_t, std::uint32_t, Attributes**) = 0;
    virtual Hr __stdcall GetCurrentMediaType(std::uint32_t, Attributes**) = 0;
    virtual Hr __stdcall SetCurrentMediaType(std::uint32_t, std::uint32_t*, Attributes*) = 0;
    virtual Hr __stdcall SetCurrentPosition(const Guid&, const PropVariant&) = 0;
    virtual Hr __stdcall ReadSample(std::uint32_t, std::uint32_t, std::uint32_t*, std::uint32_t*, std::int64_t*, Sample**) = 0;
    virtual Hr __stdcall Flush(std::uint32_t) = 0;
    virtual Hr __stdcall GetServiceForStream(std::uint32_t, const Guid&, const Guid&, void**) = 0;
    virtual Hr __stdcall GetPresentationAttribute(std::uint32_t, const Guid&, PropVariant*) = 0;
};

namespace {

inline bool ok(Hr h) { return h >= 0; }

// Un pointeur COM, rendu à sa destruction.
template <class T>
class Com {
public:
    Com() = default;
    Com(const Com&) = delete;
    Com& operator=(const Com&) = delete;
    ~Com() { reset(); }
    T** put()
    {
        reset();
        return &p_;
    }
    void reset()
    {
        if (p_) p_->Release();
        p_ = nullptr;
    }
    T* get() const { return p_; }
    T* operator->() const { return p_; }
    explicit operator bool() const { return p_ != nullptr; }

private:
    T* p_ = nullptr;
};

std::string narrow(const wchar_t* w)
{
    if (!w || !*w) return std::string();
    const int len = static_cast<int>(std::wcslen(w));
    const int n = WideCharToMultiByte(CP_UTF8, 0, w, len, nullptr, 0, nullptr, nullptr);
    std::string s(static_cast<std::size_t>(n > 0 ? n : 0), '\0');
    if (n > 0) WideCharToMultiByte(CP_UTF8, 0, w, len, &s[0], n, nullptr, nullptr);
    return s;
}

template <class F>
F symbol(HMODULE module, const char* name)
{
    return module ? reinterpret_cast<F>(reinterpret_cast<void (*)()>(GetProcAddress(module, name))) : nullptr;
}

HMODULE systemLibrary(const wchar_t* name)
{
    wchar_t dir[MAX_PATH];
    const UINT n = GetSystemDirectoryW(dir, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return nullptr;
    std::wstring path(dir, n);
    path += L"\\";
    path += name;
    return LoadLibraryW(path.c_str());
}

// Media Foundation et COM, cherchés une fois pour toutes ; jamais rendus.
struct Api {
    Hr(__stdcall* startup)(std::uint32_t, std::uint32_t) = nullptr;
    Hr(__stdcall* shutdown)() = nullptr;
    Hr(__stdcall* createAttributes)(Attributes**, std::uint32_t) = nullptr;
    Hr(__stdcall* createMediaType)(Attributes**) = nullptr;
    Hr(__stdcall* enumDevices)(Attributes*, Activate***, std::uint32_t*) = nullptr;
    Hr(__stdcall* readerFromSource)(MediaSource*, Attributes*, SourceReader**) = nullptr;
    Hr(__stdcall* readerFromUrl)(const wchar_t*, Attributes*, SourceReader**) = nullptr;
    Hr(__stdcall* coInit)(void*, std::uint32_t) = nullptr;
    void(__stdcall* coUninit)() = nullptr;
    void(__stdcall* coFree)(void*) = nullptr;
    Hr(__stdcall* clearVariant)(PropVariant*) = nullptr;
};

const Api& api()
{
    static const Api a = [] {
        Api r;
        const HMODULE plat = systemLibrary(L"mfplat.dll"), mf = systemLibrary(L"mf.dll"), rw = systemLibrary(L"mfreadwrite.dll"),
                      ole = systemLibrary(L"ole32.dll");
        r.startup = symbol<decltype(r.startup)>(plat, "MFStartup");
        r.shutdown = symbol<decltype(r.shutdown)>(plat, "MFShutdown");
        r.createAttributes = symbol<decltype(r.createAttributes)>(plat, "MFCreateAttributes");
        r.createMediaType = symbol<decltype(r.createMediaType)>(plat, "MFCreateMediaType");
        r.enumDevices = symbol<decltype(r.enumDevices)>(mf, "MFEnumDeviceSources");
        r.readerFromSource = symbol<decltype(r.readerFromSource)>(rw, "MFCreateSourceReaderFromMediaSource");
        r.readerFromUrl = symbol<decltype(r.readerFromUrl)>(rw, "MFCreateSourceReaderFromURL");
        r.coInit = symbol<decltype(r.coInit)>(ole, "CoInitializeEx");
        r.coUninit = symbol<decltype(r.coUninit)>(ole, "CoUninitialize");
        r.coFree = symbol<decltype(r.coFree)>(ole, "CoTaskMemFree");
        r.clearVariant = symbol<decltype(r.clearVariant)>(ole, "PropVariantClear");
        return r;
    }();
    if (!a.startup || !a.shutdown || !a.createAttributes || !a.createMediaType || !a.enumDevices || !a.readerFromSource || !a.readerFromUrl || !a.coInit ||
        !a.coUninit || !a.coFree)
        fail("Media Foundation est absent de ce Windows (une édition N sans le « Media Feature Pack ») : la caméra et les vidéos en ont besoin");
    return a;
}

std::string hex(Hr h)
{
    char b[16];
    std::snprintf(b, sizeof b, "0x%08X", static_cast<unsigned>(h));
    return b;
}

// Ce que dit un code d'erreur de Media Foundation (mferror.h, winerror.h), en clair quand on le connaît.
std::string reason(Hr h)
{
    switch (static_cast<std::uint32_t>(h)) {
        case 0x80070005u: return "Windows en refuse l'accès (Paramètres > Confidentialité > Caméra : autoriser les applications de bureau)";   // E_ACCESSDENIED
        case 0xC00D3704u: return "elle est prise par un autre programme";                // MF_E_HW_MFT_FAILED_START_STREAMING
        case 0xC00D3EA2u: return "elle a été débranchée";                               // MF_E_VIDEO_RECORDING_DEVICE_INVALIDATED
        case 0xC00D3EA3u: return "une autre application l'a prise";                     // MF_E_VIDEO_RECORDING_DEVICE_PREEMPTED
        case 0xC00D3E85u: return "elle a été arrêtée";                                  // MF_E_SHUTDOWN
        case 0xC00D36C4u: return "Windows ne connaît pas ce format de fichier";         // MF_E_UNSUPPORTED_BYTESTREAM_TYPE
        case 0xC00D5212u: return "Windows n'a pas de décodeur pour ce codec";           // MF_E_TOPO_CODEC_NOT_FOUND
        case 0xC00D36B4u: return "format d'image refusé";                               // MF_E_INVALIDMEDIATYPE
        case 0x80070002u: return "fichier introuvable";                                 // ERROR_FILE_NOT_FOUND
        default: return "erreur " + hex(h);
    }
}

// COM et Media Foundation pour le fil qui les crée : ouverts, puis refermés quoi qu'il arrive.
class MfScope {
public:
    MfScope() : api_(api())
    {
        const Hr com = api_.coInit(nullptr, 0x0);   // COINIT_MULTITHREADED
        comOpen_ = ok(com);
        const Hr started = api_.startup(0x00020070, 0x1);   // MF_VERSION, MFSTARTUP_LITE
        if (!ok(started)) {
            if (comOpen_) api_.coUninit();
            fail("Media Foundation ne démarre pas : " + reason(started));
        }
    }
    MfScope(const MfScope&) = delete;
    MfScope& operator=(const MfScope&) = delete;
    ~MfScope()
    {
        api_.shutdown();
        if (comOpen_) api_.coUninit();
    }
    const Api& functions() const { return api_; }

private:
    const Api& api_;
    bool comOpen_ = false;
};

// Les caméras, telles que Media Foundation les voit : leurs objets d'activation (à rendre), leurs noms et liens.
struct Devices {
    explicit Devices(const Api& a) : api_(a)
    {
        Com<Attributes> config;
        Hr hr = a.createAttributes(config.put(), 1);
        if (ok(hr)) hr = config->SetGUID(kSourceType, kVidcap);
        if (ok(hr)) hr = a.enumDevices(config.get(), &list_, &count_);
        if (!ok(hr)) fail("Windows ne dit pas ses caméras : " + reason(hr));
        for (std::uint32_t i = 0; i < count_; ++i) {
            CameraInfo c;
            c.name = text(list_[i], kFriendlyName);
            c.id = text(list_[i], kSymbolicLink);
            if (c.name.empty()) c.name = "caméra " + std::to_string(i);
            infos.push_back(c);
        }
    }
    Devices(const Devices&) = delete;
    Devices& operator=(const Devices&) = delete;
    ~Devices()
    {
        for (std::uint32_t i = 0; i < count_; ++i)
            if (list_[i]) list_[i]->Release();
        if (list_) api_.coFree(list_);
    }
    std::string text(Attributes* a, const Guid& key)
    {
        wchar_t* s = nullptr;
        std::uint32_t n = 0;
        if (!ok(a->GetAllocatedString(key, &s, &n)) || !s) return std::string();
        const std::string r = narrow(s);
        api_.coFree(s);
        return r;
    }
    Activate* at(const CameraInfo& c) const
    {
        for (std::uint32_t i = 0; i < count_; ++i)
            if (infos[i].id == c.id && infos[i].name == c.name) return list_[i];
        return nullptr;
    }

    std::vector<CameraInfo> infos;

private:
    const Api& api_;
    Activate** list_ = nullptr;
    std::uint32_t count_ = 0;
};

std::uint32_t hi32(std::uint64_t v) { return static_cast<std::uint32_t>(v >> 32); }
std::uint32_t lo32(std::uint64_t v) { return static_cast<std::uint32_t>(v & 0xFFFFFFFFu); }

std::string subtypeName(const Guid& g)
{
    if (g.d1 == kRgb32) return "RGB32";
    if (g.d1 == 0x14) return "RGB24";
    std::string s;
    for (int i = 0; i < 4; ++i) {
        const char c = static_cast<char>((g.d1 >> (8 * i)) & 0xFF);
        if (c > ' ' && c < 127) s += c;
    }
    return s.empty() ? hex(static_cast<Hr>(g.d1)) : s;
}

// Une image RGB32 (BVRX) d'un échantillon, en RVBA ; stride, celui du type, sert sans IMF2DBuffer.
bool samplePixels(Sample* sample, int w, int h, std::int32_t stride, Raster& out)
{
    Com<MediaBuffer> buffer;
    if (!ok(sample->ConvertToContiguousBuffer(buffer.put())) || !buffer) return false;
    Com<Buffer2D> two;
    if (ok(buffer->QueryInterface(kIid2DBuffer, reinterpret_cast<void**>(two.put()))) && two) {
        std::uint8_t* scan = nullptr;
        std::int32_t pitch = 0;
        if (ok(two->Lock2D(&scan, &pitch)) && scan) {
            const std::int64_t span = std::int64_t(pitch < 0 ? -pitch : pitch);
            const bool fits = span >= std::int64_t(w) * 4;
            if (fits) fromPacked([&](int y) { return scan + std::int64_t(y) * pitch; }, w, h, 4, true, out);
            two->Unlock2D();
            return fits;
        }
    }
    std::uint8_t* data = nullptr;
    std::uint32_t max = 0, cur = 0;
    if (!ok(buffer->Lock(&data, &max, &cur)) || !data) return false;
    const std::int64_t step = stride != 0 ? stride : std::int64_t(w) * 4;
    const std::int64_t span = step < 0 ? -step : step;
    const bool fits = span >= std::int64_t(w) * 4 && std::int64_t(cur) >= span * h;
    if (fits) {
        const std::uint8_t* first = step < 0 ? data + span * (h - 1) : data;
        fromPacked([&](int y) { return first + std::int64_t(y) * step; }, w, h, 4, true, out);
    }
    buffer->Unlock();
    return fits;
}

// Le type de sortie RGB32 d'un lecteur, puis sa taille et son pas.
void outputRgb32(const Api& a, SourceReader* reader, int& w, int& h, std::int32_t& stride, const std::string& what)
{
    Com<Attributes> out;
    Hr hr = a.createMediaType(out.put());
    if (ok(hr)) hr = out->SetGUID(kMajorType, kVideo);
    if (ok(hr)) hr = out->SetGUID(kSubtype, videoFormat(kRgb32));
    if (ok(hr)) hr = reader->SetCurrentMediaType(kFirstVideoStream, nullptr, out.get());
    if (!ok(hr)) fail(what + " : Windows ne sait pas convertir ses images en RVB : " + reason(hr));
    Com<Attributes> cur;
    std::uint64_t size = 0;
    if (!ok(reader->GetCurrentMediaType(kFirstVideoStream, cur.put())) || !ok(cur->GetUINT64(kFrameSize, &size))) fail(what + " : taille d'image inconnue");
    w = static_cast<int>(hi32(size));
    h = static_cast<int>(lo32(size));
    std::uint32_t s = 0;
    stride = ok(cur->GetUINT32(kDefaultStride, &s)) ? static_cast<std::int32_t>(s) : 0;
    if (w <= 0 || h <= 0 || w > fl::img::kMaxSide || h > fl::img::kMaxSide) fail(what + " : taille d'image impossible");
}

std::vector<CameraInfo> mfList()
{
    std::vector<CameraInfo> out;
    std::exception_ptr error;
    // Dans un fil à lui : COM n'est pas ouvert sur celui du programme, qui l'a peut-être déjà, autrement.
    std::thread([&] {
        try {
            MfScope mf;
            Devices d(mf.functions());
            out = d.infos;
        } catch (...) {
            error = std::current_exception();
        }
    }).join();
    if (error) std::rethrow_exception(error);
    return out;
}

class MfCamera : public Grabber {
public:
    MfCamera(const std::string& which, int rw, int rh, double rf)
    {
        std::promise<void> ready;
        std::future<void> opened = ready.get_future();
        thread_ = std::thread([this, which, rw, rh, rf, &ready] { run(which, rw, rh, rf, ready); });
        try {
            opened.get();
        } catch (...) {
            thread_.join();
            throw;
        }
    }
    ~MfCamera() override { close(); }

    void close() override
    {
        if (!thread_.joinable()) return;
        stop_ = true;
        // Une image arrive au rythme de la caméra : on l'attend, puis, si la caméra se tait, on éteint sa source.
        const double fps = fps_.load();
        const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(2000 + static_cast<int>(2000.0 / (fps > 0.5 ? fps : 0.5)));
        while (!finished_ && std::chrono::steady_clock::now() < deadline) std::this_thread::sleep_for(std::chrono::milliseconds(5));
        if (!finished_) {
            MediaSource* s = nullptr;
            {
                std::lock_guard<std::mutex> lock(sourceMutex_);
                s = source_;
                if (s) s->AddRef();   // le fil de capture peut la rendre entre-temps : on la garde
            }
            if (s) {
                std::thread([s] {
                    try {
                        MfScope mf;
                        s->Shutdown();
                    } catch (...) {
                    }
                    s->Release();
                }).join();
            }
        }
        thread_.join();
        markClosed();
    }

private:
    // Quoi qu'il arrive, une fois le lecteur rendu : la source est retirée de la vue de close(), puis éteinte (Media
    // Foundation veut qu'une source activée le soit ; rendre le lecteur l'a peut-être déjà fait), avant d'être rendue.
    struct SourceGuard {
        MfCamera& self;
        Com<MediaSource>& source;
        SourceGuard(const SourceGuard&) = delete;
        SourceGuard& operator=(const SourceGuard&) = delete;
        ~SourceGuard()
        {
            {
                std::lock_guard<std::mutex> lock(self.sourceMutex_);
                self.source_ = nullptr;
            }
            if (source) source->Shutdown();
        }
    };

    void run(const std::string& which, int rw, int rh, double rf, std::promise<void>& ready)
    {
        bool announced = false;
        try {
            MfScope mf;
            const Api& a = mf.functions();
            Com<MediaSource> source;
            SourceGuard guard{*this, source};   // après le lecteur, avant la source : voir SourceGuard
            Com<SourceReader> reader;
            {
                Devices devices(a);
                const CameraInfo chosen = resolve(which, devices.infos);
                info_ = chosen;
                Activate* activate = devices.at(chosen);
                const Hr hr = activate->ActivateObject(kIidMediaSource, reinterpret_cast<void**>(source.put()));
                if (!ok(hr)) fail("la caméra « " + chosen.name + " » ne s'ouvre pas : " + reason(hr));
            }
            {
                std::lock_guard<std::mutex> lock(sourceMutex_);
                source_ = source.get();
            }
            Com<Attributes> config;
            Hr hr = a.createAttributes(config.put(), 1);
            if (ok(hr)) hr = config->SetUINT32(kEnableVideoProcessing, 1);
            if (ok(hr)) hr = a.readerFromSource(source.get(), config.get(), reader.put());
            if (!ok(hr)) fail("la caméra « " + info_.name + " » ne s'ouvre pas : " + reason(hr));
            negotiate(a, reader.get(), rw, rh, rf);
            announced = true;
            ready.set_value();
            capture(a, reader.get());
        } catch (...) {
            if (!announced) ready.set_exception(std::current_exception());
            else broken("la caméra « " + info_.name + " » s'est arrêtée");
        }
        finished_ = true;
    }

    // Le type natif le plus proche de la demande (la taille, puis la cadence, puis les formats non compressés),
    // puis la sortie en RGB32 ; un type que Windows ne sait pas convertir laisse la place au suivant.
    void negotiate(const Api& a, SourceReader* reader, int rw, int rh, double rf)
    {
        struct Native {
            std::uint32_t index;
            int w, h;
            double fps;
            std::string pixel;
            int rank;
        };
        std::vector<Native> natives;
        for (std::uint32_t i = 0; i < 1000; ++i) {
            Com<Attributes> t;
            const Hr hr = reader->GetNativeMediaType(kFirstVideoStream, i, t.put());
            if (hr == kNoMoreTypes || !ok(hr)) break;
            Guid sub{};
            std::uint64_t size = 0, rate = 0;
            if (!ok(t->GetGUID(kSubtype, &sub)) || !ok(t->GetUINT64(kFrameSize, &size))) continue;
            (void)t->GetUINT64(kFrameRate, &rate);
            const double fps = lo32(rate) ? double(hi32(rate)) / double(lo32(rate)) : 0.0;
            const std::string name = subtypeName(sub);
            const int rank = name == "YUY2" ? 0 : name == "NV12" ? 1 : name == "MJPG" ? 2 : name == "RGB24" || name == "RGB32" ? 3 : 4;
            natives.push_back({i, static_cast<int>(hi32(size)), static_cast<int>(lo32(size)), fps, name, rank});
        }
        if (natives.empty()) fail("la caméra « " + info_.name + " » ne dit aucun format d'image");
        std::stable_sort(natives.begin(), natives.end(), [&](const Native& x, const Native& y) {
            const auto size = [&](const Native& n) {
                return (rw > 0 || rh > 0) ? double((rw > 0 ? std::abs(n.w - rw) : 0) + (rh > 0 ? std::abs(n.h - rh) : 0)) - 1e-9 * n.w * n.h : -double(n.w) * double(n.h);
            };
            const auto speed = [&](const Native& n) { return rf > 0 ? std::fabs(n.fps - rf) : -n.fps; };
            if (std::fabs(size(x) - size(y)) > 1e-6) return size(x) < size(y);
            if (std::fabs(speed(x) - speed(y)) > 1e-6) return speed(x) < speed(y);
            return x.rank < y.rank;
        });
        std::string refused;
        for (const Native& n : natives) {
            Com<Attributes> t;
            if (!ok(reader->GetNativeMediaType(kFirstVideoStream, n.index, t.put()))) continue;
            if (!ok(reader->SetCurrentMediaType(kFirstVideoStream, nullptr, t.get()))) continue;
            try {
                int w = 0, h = 0;
                std::int32_t stride = 0;
                outputRgb32(a, reader, w, h, stride, "la caméra « " + info_.name + " »");
                width_ = w;
                height_ = h;
                stride_ = stride;
                fps_ = n.fps;
                setFormat({w, h, n.fps, n.pixel});
                return;
            } catch (const Failure& e) {
                if (refused.empty()) refused = e.what();
            }
        }
        fail(refused.empty() ? "la caméra « " + info_.name + " » refuse tous ses formats" : refused);
    }

    void capture(const Api& a, SourceReader* reader)
    {
        Raster work;
        while (!stop_) {
            std::uint32_t stream = 0, flags = 0;
            std::int64_t time = 0;
            Com<Sample> sample;
            const Hr hr = reader->ReadSample(kFirstVideoStream, 0, &stream, &flags, &time, sample.put());
            if (stop_) break;
            if (!ok(hr) || (flags & kFlagError)) {
                // Une erreur sans code (le drapeau seul), ou l'appareil invalidé : débranchée.
                const bool unplugged = ok(hr) || static_cast<std::uint32_t>(hr) == 0xC00D3EA2u;
                broken("la caméra « " + info_.name + " » ne répond plus : " + (unplugged ? std::string("débranchée ?") : reason(hr)));
                return;
            }
            if (flags & kFlagEnd) {
                broken("la caméra « " + info_.name + " » a cessé d'envoyer des images");
                return;
            }
            if (flags & kFlagTypeChanged) {
                int w = 0, h = 0;
                std::int32_t stride = 0;
                outputRgb32(a, reader, w, h, stride, "la caméra « " + info_.name + " »");
                width_ = w;
                height_ = h;
                stride_ = stride;
                CameraFormat f = format();
                f.width = w;
                f.height = h;
                setFormat(f);
            }
            if (!sample) continue;   // un battement du flux, sans image
            if (samplePixels(sample.get(), width_, height_, stride_, work)) deliver(work);
        }
    }

    std::thread thread_;
    std::atomic<bool> stop_{false}, finished_{false};
    std::mutex sourceMutex_;
    MediaSource* source_ = nullptr;   // pour l'éteindre d'ailleurs, si la caméra se tait
    int width_ = 0, height_ = 0;
    std::int32_t stride_ = 0;
    std::atomic<double> fps_{0};
};

// Un fil où vivent les objets COM d'une vidéo : chaque appel y est fait, l'un après l'autre.
class ComWorker {
public:
    ComWorker()
    {
        std::promise<void> ready;
        std::future<void> started = ready.get_future();
        thread_ = std::thread([this, &ready] {
            std::unique_ptr<MfScope> mf;
            try {
                mf = std::make_unique<MfScope>();
            } catch (...) {
                ready.set_exception(std::current_exception());
                return;
            }
            ready.set_value();
            std::unique_lock<std::mutex> lock(m_);
            for (;;) {
                cv_.wait(lock, [this] { return quit_ || task_; });
                if (task_) {
                    std::function<void()> t = std::move(task_);
                    task_ = nullptr;
                    lock.unlock();
                    t();
                    lock.lock();
                    done_ = true;
                    cv_.notify_all();
                    continue;
                }
                if (quit_) break;
            }
        });
        try {
            started.get();
        } catch (...) {
            thread_.join();
            throw;
        }
    }
    ~ComWorker()
    {
        {
            std::lock_guard<std::mutex> lock(m_);
            quit_ = true;
        }
        cv_.notify_all();
        thread_.join();
    }
    template <class F>
    void call(F f)
    {
        std::exception_ptr error;
        std::unique_lock<std::mutex> lock(m_);
        done_ = false;
        task_ = [&] {
            try {
                f();
            } catch (...) {
                error = std::current_exception();
            }
        };
        cv_.notify_all();
        cv_.wait(lock, [this] { return done_; });
        lock.unlock();
        if (error) std::rethrow_exception(error);
    }

private:
    std::thread thread_;
    std::mutex m_;
    std::condition_variable cv_;
    std::function<void()> task_;
    bool done_ = false, quit_ = false;
};

// Une vidéo que Windows lit : MP4, MOV, WMV, AVI d'un autre codec…
class MfVideo : public VideoReader {
public:
    explicit MfVideo(const std::string& path) : path_(path)
    {
        std::error_code ec;
        const std::filesystem::path p = std::filesystem::absolute(std::filesystem::u8path(path), ec);
        if (!std::filesystem::is_regular_file(p, ec)) throw FileFailure("impossible d'ouvrir la vidéo", path, std::make_error_code(std::errc::no_such_file_or_directory));
        worker_ = std::make_unique<ComWorker>();
        worker_->call([&] { open(p.wstring()); });
    }
    ~MfVideo() override { close(); }

    int width() const override { return width_; }
    int height() const override { return height_; }
    double fps() const override { return fps_; }
    std::int64_t frames() const override { return frames_; }
    double duration() const override { return duration_; }
    std::string codec() const override { return codec_; }

    bool read(std::int64_t index, Raster& image, std::int64_t& number) override
    {
        if (!worker_) fail("la vidéo « " + path_ + " » est fermée");
        bool got = false;
        worker_->call([&] { got = readOn(index, image, number); });
        return got;
    }

    void close() override
    {
        if (!worker_) return;
        worker_->call([&] { reader_.reset(); });
        worker_.reset();
    }

private:
    void open(const std::wstring& path)
    {
        const Api& a = api();
        Com<Attributes> config;
        Hr hr = a.createAttributes(config.put(), 1);
        if (ok(hr)) hr = config->SetUINT32(kEnableVideoProcessing, 1);
        if (ok(hr)) hr = a.readerFromUrl(path.c_str(), config.get(), reader_.put());
        if (!ok(hr)) fail("la vidéo « " + path_ + " » ne se lit pas : " + reason(hr));
        (void)reader_->SetStreamSelection(kAllStreams, 0);
        hr = reader_->SetStreamSelection(kFirstVideoStream, 1);
        if (!ok(hr)) fail("la vidéo « " + path_ + " » n'a pas d'image : " + reason(hr));
        Com<Attributes> native;
        if (ok(reader_->GetNativeMediaType(kFirstVideoStream, 0, native.put()))) {
            Guid sub{};
            std::uint64_t rate = 0;
            if (ok(native->GetGUID(kSubtype, &sub))) codec_ = subtypeName(sub);
            if (ok(native->GetUINT64(kFrameRate, &rate)) && lo32(rate)) fps_ = double(hi32(rate)) / double(lo32(rate));
        }
        outputRgb32(a, reader_.get(), width_, height_, stride_, "la vidéo « " + path_ + " »");
        PropVariant d;
        if (ok(reader_->GetPresentationAttribute(kMediaSource, kDuration, &d)) && d.vt == kVtUi8) duration_ = double(d.v.uhVal) / 1e7;
        if (a.clearVariant) a.clearVariant(&d);
        frames_ = fps_ > 0 ? static_cast<std::int64_t>(std::llround(duration_ * fps_)) : 0;
    }

    bool readOn(std::int64_t index, Raster& image, std::int64_t& number)
    {
        if (!reader_) fail("la vidéo « " + path_ + " » est fermée");
        const double frame = fps_ > 0 ? 1.0 / fps_ : 0.04;
        if (index >= 0 && index != next_) {
            // Un saut : Windows se place à l'image clé d'avant, puis on avance jusqu'à celle qu'on veut.
            PropVariant at;
            at.vt = kVtI8;
            at.v.hVal = static_cast<std::int64_t>(std::llround(double(index) * frame * 1e7));
            const Hr hr = reader_->SetCurrentPosition(kNull, at);
            if (!ok(hr)) fail("la vidéo « " + path_ + " » ne permet pas d'aller à l'image " + std::to_string(index) + " : " + reason(hr));
        }
        const double target = index >= 0 ? double(index) * frame : -1.0;
        for (int guard = 0; guard < 100000; ++guard) {
            std::uint32_t stream = 0, flags = 0;
            std::int64_t time = 0;
            Com<Sample> sample;
            const Hr hr = reader_->ReadSample(kFirstVideoStream, 0, &stream, &flags, &time, sample.put());
            if (!ok(hr) || (flags & kFlagError)) fail("la vidéo « " + path_ + " » est illisible" + (ok(hr) ? std::string() : " : " + reason(hr)));
            if (flags & kFlagEnd) {
                next_ = frames_ > 0 ? frames_ : next_;
                return false;
            }
            if (flags & kFlagTypeChanged) outputRgb32(api(), reader_.get(), width_, height_, stride_, "la vidéo « " + path_ + " »");
            if (!sample) continue;
            const double seconds = double(time) / 1e7;
            if (target >= 0 && seconds < target - frame / 2) continue;   // pas encore l'image voulue
            if (!samplePixels(sample.get(), width_, height_, stride_, image)) fail("la vidéo « " + path_ + " » : une image illisible");
            number = static_cast<std::int64_t>(std::llround(seconds / frame));
            next_ = number + 1;
            return true;
        }
        fail("la vidéo « " + path_ + " » : l'image " + std::to_string(index) + " ne vient pas");
    }

    std::string path_;
    std::unique_ptr<ComWorker> worker_;
    Com<SourceReader> reader_;
    int width_ = 0, height_ = 0;
    std::int32_t stride_ = 0;
    double fps_ = 0, duration_ = 0;
    std::int64_t frames_ = 0, next_ = 0;
    std::string codec_ = "?";
};

#endif

}  // namespace

// ------------------------------------------------------------------------------------------------------------------
// L'interface
// ------------------------------------------------------------------------------------------------------------------

#if defined(FL_VID_V4L2)
namespace {
// Les caméras ; refused reçoit les nœuds que l'utilisateur n'a pas le droit d'ouvrir.
std::vector<CameraInfo> v4l2List(std::vector<std::string>* refused)
{
    std::vector<CameraInfo> out;
    for (const std::string& path : videoNodes()) {
        const int fd = ::open(path.c_str(), O_RDWR | O_NONBLOCK | O_CLOEXEC);
        if (fd < 0) {
            if ((errno == EACCES || errno == EPERM) && refused) refused->push_back(path);
            continue;
        }
        v4l2_capability cap{};
        if (xioctl(fd, VIDIOC_QUERYCAP, &cap) == 0) {
            const std::uint32_t caps = deviceCaps(cap);
            if ((caps & V4L2_CAP_VIDEO_CAPTURE) && (caps & V4L2_CAP_STREAMING)) out.push_back({cardName(cap), path});
        }
        ::close(fd);
    }
    return out;
}
}  // namespace
#endif

std::vector<CameraInfo> listCameras()
{
#if defined(FL_VID_V4L2)
    return v4l2List(nullptr);
#elif defined(FL_VID_WINDOWS)
    return mfList();
#else
    throw Unsupported("la caméra ne se lit que sous Windows et sous Linux");
#endif
}

std::unique_ptr<Camera> openCamera(const std::string& which, int width, int height, double fps)
{
    if (width < 0 || height < 0 || width > fl::img::kMaxSide || height > fl::img::kMaxSide) fail("la taille demandée à la caméra est impossible");
    if (fps < 0 || fps > 1000) fail("la cadence demandée à la caméra va de 0 (celle de la caméra) à 1000 images par seconde");
#if defined(FL_VID_V4L2)
    // Un nœud interdit, désigné ou seul : le dire, plutôt qu'« aucune caméra ».
    std::vector<std::string> refused;
    const std::vector<CameraInfo> all = v4l2List(&refused);
    const bool named = std::find(refused.begin(), refused.end(), which) != refused.end();
    if (named || (all.empty() && !refused.empty())) fail(denied(named ? which : refused.front()));
    return std::make_unique<V4l2Camera>(resolve(which, all), width, height, fps);
#elif defined(FL_VID_WINDOWS)
    return std::make_unique<MfCamera>(which, width, height, fps);
#else
    (void)which;
    throw Unsupported("la caméra ne se lit que sous Windows et sous Linux");
#endif
}

std::unique_ptr<VideoReader> openVideo(const std::string& path)
{
    std::string unsupported;
    std::unique_ptr<VideoReader> avi = detail::openAvi(path, unsupported);
    if (avi) return avi;
#if defined(FL_VID_WINDOWS)
    return std::make_unique<MfVideo>(path);
#else
    if (!unsupported.empty())
        throw Unsupported("la vidéo « " + path + " » est un AVI en " + unsupported +
                          " : hors de Windows, Filaire ne lit que l'AVI en MJPEG ou non compressé (celui qu'écrit « Créer une vidéo »)");
    throw Unsupported("« " + path + " » n'est pas un AVI : un MP4, un MOV ou un WMV ne se lit que sous Windows ; ailleurs, l'AVI en MJPEG ou non compressé");
#endif
}

}  // namespace fl::vid
