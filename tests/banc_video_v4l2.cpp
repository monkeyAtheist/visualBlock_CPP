// banc_video_v4l2.cpp — la branche Linux de video_transport.cpp (la famille Vidéo, 0.51), exécutée contre de fausses
// caméras V4L2 : des nœuds /dev/videoN qui n'en sont pas (un nœud de métadonnées, un pilote d'avant device_caps, un nœud
// interdit), des caméras aux tailles discrètes ou pas à pas, aux cadences discrètes, continues ou tues, une qui ne dit
// pas ses tailles ; les neuf formats que Filaire lit ; des images abîmées, marquées en erreur, trop courtes ; une caméra
// débranchée en route ; et les refus du pilote (prise, accès, format imposé, mémoire, bande passante USB).
//
// Les appels au système de video_transport.cpp (open, close, ioctl, mmap, munmap, poll) sont détournés par l'éditeur
// de liens vers les doublures de ce fichier, qui reproduisent le comportement documenté de V4L2 et de videobuf2 :
// S_FMT ajuste la taille demandée à ce que la caméra offre ; REQBUFS(0) refuse tant qu'un tampon est encore partagé
// (EBUSY) ; S_FMT refuse tant que des tampons existent ; une image arrive dans un tampon rendu au pilote, ou se perd.
//
// Les doublures surveillent aussi la discipline de qui les appelle : un descripteur ou un tampon jamais rendu, REQBUFS(0)
// en plein flux ou avec des tampons partagés, un tampon rendu deux fois, un ioctl sur un descripteur fermé… autant de
// fautes qu'elles comptent, et que le banc veut à zéro.
//
//   g++ -std=c++17 -U_FORTIFY_SOURCE -I resources tests/banc_video_v4l2.cpp resources/video_transport.cpp
//       resources/video_avi.cpp resources/image_codecs.cpp -pthread
//       -Wl,--wrap=open,--wrap=close,--wrap=ioctl,--wrap=mmap,--wrap=munmap,--wrap=poll -o banc
//   ./banc liste | choix <caméra> <largeur> <hauteur> <cadence> | brut <format> <largeur> <hauteur> <entrée> <sortie> [marge]
//          | cadence | panne <cas> | fautes | refus <cas> | tout
#include <fcntl.h>
#include <linux/videodev2.h>
#include <poll.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

#include <algorithm>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <fstream>
#include <iterator>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "video_transport.h"

extern "C" {
int __real_open(const char* path, int flags, ...);
int __real_close(int fd);
int __real_ioctl(int fd, unsigned long request, ...);
void* __real_mmap(void* addr, size_t length, int prot, int flags, int fd, off_t offset);
int __real_munmap(void* addr, size_t length);
int __real_poll(pollfd* fds, nfds_t n, int timeout);
}

namespace faux {

using Clock = std::chrono::steady_clock;

struct Taille {
    int w, h;
};
struct Intervalle {
    std::uint32_t num, den;
};

struct Format {
    std::uint32_t pixel;
    std::vector<Taille> tailles;                // discrètes…
    bool pas = false;                           // … ou pas à pas
    v4l2_frmsize_stepwise sw{};
    std::vector<Intervalle> intervalles;        // discrets ; vides et pas continus : le pilote ne les dit pas
    bool continu = false;
    v4l2_frmival_stepwise iv{};
};

struct Camera {
    std::string carte;
    std::uint32_t caps = V4L2_CAP_VIDEO_CAPTURE | V4L2_CAP_STREAMING;   // ce que fait le nœud
    bool ancien = false;          // un pilote d'avant device_caps : capabilities seul
    std::uint32_t physique = 0;   // ce que fait l'appareil entier (capabilities), quand le nœud n'en fait qu'une part
    std::vector<Format> formats;
    int ouverture = 0;            // errno de open
    bool taillesMuettes = false;  // ENUM_FRAMESIZES échoue
    std::uint32_t pixelActuel = V4L2_PIX_FMT_YUYV;
    Taille actuelle{640, 480};
    std::uint32_t impose = 0;     // S_FMT rend ce format quoi qu'on demande
    int sfmt = 0, streamon = 0, mmapErr = 0;
    std::uint32_t accorde = 4;    // les tampons que REQBUFS accorde, au plus
    bool parm = true;             // V4L2_CAP_TIMEPERFRAME
    Intervalle cadence{1, 30};
    std::uint32_t marge = 0;      // octets en bout de ligne
    // La production.
    int periode = 0;              // µs entre deux images ; 0 : aucune
    std::vector<std::uint8_t> contenu;   // l'image brute servie ; vide : un motif
    int debrancheApres = -1, enodevApres = -1, arretApres = -1;
    int erreurChaque = 0, abimeeChaque = 0, courteChaque = 0;
};

struct Tampon {
    std::vector<std::uint8_t> memoire;
    bool partage = false, rendu = false, pret = false;
    std::uint32_t utilise = 0, drapeaux = 0;
};

struct Ouvert {
    std::string chemin;
    Camera* cam = nullptr;
    std::uint32_t pixel = 0, largeur = 0, hauteur = 0, ligne = 0, taille = 0;
    Intervalle cadence{1, 30};
    std::vector<Tampon> tampons;
    std::deque<std::uint32_t> prets;
    bool flux = false;
    Clock::time_point debut;
    long produites = 0, servies = 0;
    std::uint32_t sequence = 0;
};

std::mutex g_m;
std::string g_dir;
std::map<std::string, Camera> g_cameras;   // par nom de nœud
std::map<int, Ouvert> g_fds;
std::map<void*, std::pair<int, std::uint32_t>> g_maps;
std::vector<std::string> g_fautes;
int g_prochain = 900;
int g_ouverts = 0, g_reqbufs0 = 0, g_streamoff = 0;

void faute(const std::string& f) { g_fautes.push_back(f); }

bool estFaux(const char* path) { return !g_dir.empty() && std::strncmp(path, g_dir.c_str(), g_dir.size()) == 0 && path[g_dir.size()] == '/'; }

const Format* formatDe(const Camera& c, std::uint32_t pixel)
{
    for (const Format& f : c.formats)
        if (f.pixel == pixel) return &f;
    return nullptr;
}

bool compresse(std::uint32_t p) { return p == V4L2_PIX_FMT_MJPEG || p == V4L2_PIX_FMT_JPEG || p == V4L2_PIX_FMT_H264; }

std::uint32_t octetsParLigne(std::uint32_t p, std::uint32_t w)
{
    switch (p) {
        case V4L2_PIX_FMT_GREY:
        case V4L2_PIX_FMT_NV12:
        case V4L2_PIX_FMT_YUV420: return w;
        case V4L2_PIX_FMT_RGB24:
        case V4L2_PIX_FMT_BGR24: return w * 3;
        default: return w * 2;
    }
}

void ajuste(Ouvert& o, std::uint32_t pixel, std::uint32_t w, std::uint32_t h)
{
    Camera& c = *o.cam;
    if (c.impose) pixel = c.impose;
    const Format* f = formatDe(c, pixel);
    if (!f) f = &c.formats.front();   // un pilote prend son format par défaut
    pixel = f->pixel;
    if (f->pas) {
        const auto snap = [](std::uint32_t v, std::uint32_t lo, std::uint32_t hi, std::uint32_t step) {
            v = std::clamp(v, lo, hi);
            return step > 1 ? lo + (v - lo) / step * step : v;
        };
        w = snap(w, f->sw.min_width, f->sw.max_width, f->sw.step_width);
        h = snap(h, f->sw.min_height, f->sw.max_height, f->sw.step_height);
    } else if (!f->tailles.empty()) {
        const Taille* best = &f->tailles.front();
        long bd = -1;
        for (const Taille& t : f->tailles) {
            const long d = std::labs(long(t.w) - long(w)) + std::labs(long(t.h) - long(h));
            if (bd < 0 || d < bd) bd = d, best = &t;
        }
        w = std::uint32_t(best->w), h = std::uint32_t(best->h);
    }
    o.pixel = pixel;
    o.largeur = w;
    o.hauteur = h;
    o.ligne = compresse(pixel) ? 0 : octetsParLigne(pixel, w) + c.marge;
    o.taille = compresse(pixel) ? w * h * 2 + 4096
               : (pixel == V4L2_PIX_FMT_NV12 || pixel == V4L2_PIX_FMT_YUV420) ? o.ligne * h * 3 / 2 : o.ligne * h;
}

// Une image produite dans un tampon : le contenu servi, ou un motif qui change d'une image à l'autre.
void remplit(Ouvert& o, Tampon& t, long k)
{
    Camera& c = *o.cam;
    std::fill(t.memoire.begin(), t.memoire.end(), 0);
    std::uint32_t n;
    if (!c.contenu.empty()) {
        n = std::uint32_t(std::min<std::size_t>(c.contenu.size(), t.memoire.size()));
        std::memcpy(t.memoire.data(), c.contenu.data(), n);
    } else if (compresse(o.pixel)) {
        fl::img::Raster r = fl::img::blank(int(o.largeur), int(o.hauteur), 0xFF000000u | std::uint32_t((k * 40) & 0xFF) << 16 | 0x8040u);
        const std::vector<std::uint8_t> jpeg = fl::img::encodeJpeg(r, 80);
        n = std::uint32_t(std::min(jpeg.size(), t.memoire.size()));
        std::memcpy(t.memoire.data(), jpeg.data(), n);
    } else {
        n = o.taille;
        for (std::uint32_t i = 0; i < n; ++i) t.memoire[i] = std::uint8_t((i * 7 + std::uint32_t(k) * 13) & 0xFF);
    }
    t.utilise = n;
    t.drapeaux = 0;
    if (c.erreurChaque && k % c.erreurChaque == 1) t.drapeaux |= V4L2_BUF_FLAG_ERROR;
    if (c.courteChaque && k % c.courteChaque == 1) t.utilise = n / 3;
    if (c.abimeeChaque && k % c.abimeeChaque == 1) {
        // Une image MJPEG coupée en route, comme quand le bus USB sature : ses en-têtes entiers, la moitié de ses données.
        std::uint32_t sos = 0;
        while (sos + 1 < n && !(t.memoire[sos] == 0xFF && t.memoire[sos + 1] == 0xDA)) ++sos;
        t.utilise = sos + (n - sos) / 2;
    }
}

// Les images dues depuis le début du flux : chacune prend un tampon rendu au pilote, ou se perd faute de tampon.
void produit(Ouvert& o)
{
    Camera& c = *o.cam;
    if (!o.flux || c.periode <= 0) return;
    const long ecoule = long(std::chrono::duration_cast<std::chrono::microseconds>(Clock::now() - o.debut).count());
    const long dues = ecoule / c.periode + 1;
    while (o.produites < dues && (c.arretApres < 0 || o.produites < c.arretApres)) {
        const long k = ++o.produites;
        for (std::uint32_t i = 0; i < o.tampons.size(); ++i) {
            Tampon& t = o.tampons[i];
            if (t.rendu && !t.pret) {
                remplit(o, t, k);
                t.pret = true;
                o.prets.push_back(i);
                break;
            }
        }
    }
}

int erreur(int e)
{
    errno = e;
    return -1;
}

int ouvre(const char* path)
{
    std::lock_guard<std::mutex> lock(g_m);
    const std::string nom = std::string(path).substr(g_dir.size() + 1);
    auto it = g_cameras.find(nom);
    if (it == g_cameras.end()) return erreur(ENOENT);
    if (it->second.ouverture) return erreur(it->second.ouverture);
    const int fd = g_prochain++;
    Ouvert& o = g_fds[fd];
    o.chemin = path;
    o.cam = &it->second;
    o.pixel = it->second.pixelActuel;
    o.cadence = it->second.cadence;
    ajuste(o, it->second.pixelActuel, std::uint32_t(it->second.actuelle.w), std::uint32_t(it->second.actuelle.h));
    ++g_ouverts;
    return fd;
}

int ferme(int fd)
{
    std::lock_guard<std::mutex> lock(g_m);
    auto it = g_fds.find(fd);
    if (it == g_fds.end()) return erreur(EBADF);
    for (const Tampon& t : it->second.tampons)
        if (t.partage) faute("close avec un tampon encore partagé (" + it->second.chemin + ")");
    g_fds.erase(it);
    --g_ouverts;
    return 0;
}

int controle(int fd, unsigned long req, void* arg)
{
    std::lock_guard<std::mutex> lock(g_m);
    auto it = g_fds.find(fd);
    if (it == g_fds.end()) {
        faute("ioctl sur un descripteur fermé");
        return erreur(EBADF);
    }
    Ouvert& o = it->second;
    Camera& c = *o.cam;
    switch (req) {
        case VIDIOC_QUERYCAP: {
            auto* cap = static_cast<v4l2_capability*>(arg);
            std::memset(cap, 0, sizeof *cap);
            std::snprintf(reinterpret_cast<char*>(cap->driver), sizeof cap->driver, "faux");
            std::strncpy(reinterpret_cast<char*>(cap->card), c.carte.c_str(), sizeof cap->card);   // sans zéro final s'il remplit tout
            if (c.ancien) {
                cap->capabilities = c.caps;
            } else {
                cap->capabilities = (c.physique ? c.physique : c.caps) | V4L2_CAP_DEVICE_CAPS;
                cap->device_caps = c.caps;
            }
            return 0;
        }
        case VIDIOC_ENUM_FMT: {
            auto* d = static_cast<v4l2_fmtdesc*>(arg);
            if (d->type != V4L2_BUF_TYPE_VIDEO_CAPTURE || d->index >= c.formats.size()) return erreur(EINVAL);
            d->pixelformat = c.formats[d->index].pixel;
            d->flags = compresse(d->pixelformat) ? V4L2_FMT_FLAG_COMPRESSED : 0;
            return 0;
        }
        case VIDIOC_ENUM_FRAMESIZES: {
            auto* fs = static_cast<v4l2_frmsizeenum*>(arg);
            const Format* f = formatDe(c, fs->pixel_format);
            if (c.taillesMuettes) return erreur(ENOTTY);
            if (!f) return erreur(EINVAL);
            if (f->pas) {
                if (fs->index) return erreur(EINVAL);
                fs->type = V4L2_FRMSIZE_TYPE_STEPWISE;
                fs->stepwise = f->sw;
                return 0;
            }
            if (fs->index >= f->tailles.size()) return erreur(EINVAL);
            fs->type = V4L2_FRMSIZE_TYPE_DISCRETE;
            fs->discrete.width = std::uint32_t(f->tailles[fs->index].w);
            fs->discrete.height = std::uint32_t(f->tailles[fs->index].h);
            return 0;
        }
        case VIDIOC_ENUM_FRAMEINTERVALS: {
            auto* fi = static_cast<v4l2_frmivalenum*>(arg);
            const Format* f = formatDe(c, fi->pixel_format);
            if (!f) return erreur(EINVAL);
            if (f->intervalles.empty() && !f->continu) return erreur(ENOTTY);   // le pilote ne les dit pas
            bool taille = f->pas;
            for (const Taille& t : f->tailles) taille = taille || (std::uint32_t(t.w) == fi->width && std::uint32_t(t.h) == fi->height);
            if (!taille) {
                faute("ENUM_FRAMEINTERVALS d'une taille que la caméra n'offre pas");
                return erreur(EINVAL);
            }
            if (f->continu) {
                if (fi->index) return erreur(EINVAL);
                fi->type = V4L2_FRMIVAL_TYPE_CONTINUOUS;
                fi->stepwise = f->iv;
                return 0;
            }
            if (fi->index >= f->intervalles.size()) return erreur(EINVAL);
            fi->type = V4L2_FRMIVAL_TYPE_DISCRETE;
            fi->discrete.numerator = f->intervalles[fi->index].num;
            fi->discrete.denominator = f->intervalles[fi->index].den;
            return 0;
        }
        case VIDIOC_G_FMT:
        case VIDIOC_S_FMT: {
            auto* f = static_cast<v4l2_format*>(arg);
            if (f->type != V4L2_BUF_TYPE_VIDEO_CAPTURE) return erreur(EINVAL);
            if (req == VIDIOC_S_FMT) {
                if (!o.tampons.empty()) {
                    faute("S_FMT alors que des tampons existent");
                    return erreur(EBUSY);
                }
                if (c.sfmt) return erreur(c.sfmt);
                ajuste(o, f->fmt.pix.pixelformat, f->fmt.pix.width, f->fmt.pix.height);
                // Une cadence qui n'existe pas pour la nouvelle taille revient à la première qu'elle offre.
                if (const Format* fm = formatDe(c, o.pixel); fm && !fm->intervalles.empty()) o.cadence = fm->intervalles.front();
            }
            std::memset(&f->fmt.pix, 0, sizeof f->fmt.pix);
            f->fmt.pix.width = o.largeur;
            f->fmt.pix.height = o.hauteur;
            f->fmt.pix.pixelformat = o.pixel;
            f->fmt.pix.field = V4L2_FIELD_NONE;
            f->fmt.pix.bytesperline = o.ligne;
            f->fmt.pix.sizeimage = o.taille;
            return 0;
        }
        case VIDIOC_G_PARM:
        case VIDIOC_S_PARM: {
            auto* p = static_cast<v4l2_streamparm*>(arg);
            if (p->type != V4L2_BUF_TYPE_VIDEO_CAPTURE) return erreur(EINVAL);
            if (req == VIDIOC_S_PARM) {
                if (!c.parm) {
                    faute("S_PARM d'une caméra sans V4L2_CAP_TIMEPERFRAME");
                    return erreur(ENOTTY);
                }
                if (o.flux) faute("S_PARM en plein flux");
                const Intervalle demande{p->parm.capture.timeperframe.numerator, p->parm.capture.timeperframe.denominator};
                const Format* fm = formatDe(c, o.pixel);
                if (fm && fm->continu) {
                    o.cadence = demande;
                } else if (fm && !fm->intervalles.empty()) {
                    // Le plus proche de ce que la caméra offre.
                    const double voulu = double(demande.den) / double(demande.num);
                    Intervalle best = fm->intervalles.front();
                    for (const Intervalle& i : fm->intervalles)
                        if (std::fabs(double(i.den) / i.num - voulu) < std::fabs(double(best.den) / best.num - voulu)) best = i;
                    o.cadence = best;
                }
            }
            std::memset(&p->parm, 0, sizeof p->parm);
            p->parm.capture.capability = c.parm ? V4L2_CAP_TIMEPERFRAME : 0;
            p->parm.capture.timeperframe = {o.cadence.num, o.cadence.den};
            return 0;
        }
        case VIDIOC_REQBUFS: {
            auto* r = static_cast<v4l2_requestbuffers*>(arg);
            if (r->type != V4L2_BUF_TYPE_VIDEO_CAPTURE || r->memory != V4L2_MEMORY_MMAP) return erreur(EINVAL);
            if (r->count == 0) {
                ++g_reqbufs0;
                if (o.flux) faute("REQBUFS(0) en plein flux");
                for (const Tampon& t : o.tampons)
                    if (t.partage) {
                        faute("REQBUFS(0) avec des tampons encore partagés");
                        return erreur(EBUSY);
                    }
                o.tampons.clear();
                o.prets.clear();
                return 0;
            }
            if (!o.tampons.empty()) {
                faute("REQBUFS alors que des tampons existent");
                return erreur(EBUSY);
            }
            r->count = std::min(r->count, c.accorde);
            o.tampons.assign(r->count, Tampon{});
            for (Tampon& t : o.tampons) t.memoire.assign(o.taille, 0);
            return 0;
        }
        case VIDIOC_QUERYBUF: {
            auto* b = static_cast<v4l2_buffer*>(arg);
            if (b->index >= o.tampons.size()) return erreur(EINVAL);
            b->length = std::uint32_t(o.tampons[b->index].memoire.size());
            b->m.offset = b->index * 0x100000u;
            return 0;
        }
        case VIDIOC_QBUF: {
            auto* b = static_cast<v4l2_buffer*>(arg);
            if (b->index >= o.tampons.size()) return erreur(EINVAL);
            Tampon& t = o.tampons[b->index];
            if (t.rendu) {
                faute("QBUF d'un tampon déjà rendu au pilote");
                return erreur(EINVAL);
            }
            t.rendu = true;
            t.pret = false;
            return 0;
        }
        case VIDIOC_DQBUF: {
            auto* b = static_cast<v4l2_buffer*>(arg);
            if (!o.flux) return erreur(EINVAL);
            if (c.enodevApres >= 0 && o.servies >= c.enodevApres) return erreur(ENODEV);
            if (o.prets.empty()) return erreur(EAGAIN);
            const std::uint32_t i = o.prets.front();
            o.prets.pop_front();
            Tampon& t = o.tampons[i];
            t.rendu = false;
            t.pret = false;
            b->index = i;
            b->bytesused = t.utilise;
            b->flags = t.drapeaux | V4L2_BUF_FLAG_MAPPED;
            b->sequence = o.sequence++;
            b->field = V4L2_FIELD_NONE;
            ++o.servies;
            return 0;
        }
        case VIDIOC_STREAMON: {
            if (c.streamon) return erreur(c.streamon);
            if (o.tampons.empty()) return erreur(EINVAL);
            o.flux = true;
            o.debut = Clock::now();
            return 0;
        }
        case VIDIOC_STREAMOFF: {
            ++g_streamoff;
            o.flux = false;
            o.prets.clear();
            for (Tampon& t : o.tampons) t.rendu = t.pret = false;
            return 0;
        }
        default: return erreur(ENOTTY);
    }
}

void* partage(std::size_t length, int fd, off_t offset)
{
    std::lock_guard<std::mutex> lock(g_m);
    auto it = g_fds.find(fd);
    if (it == g_fds.end()) {
        errno = EBADF;
        return MAP_FAILED;
    }
    Ouvert& o = it->second;
    if (o.cam->mmapErr) {
        errno = o.cam->mmapErr;
        return MAP_FAILED;
    }
    const std::uint32_t i = std::uint32_t(offset / 0x100000);
    if (offset % 0x100000 || i >= o.tampons.size() || length != o.tampons[i].memoire.size()) {
        errno = EINVAL;
        return MAP_FAILED;
    }
    if (o.tampons[i].partage) faute("un tampon partagé deux fois");
    o.tampons[i].partage = true;
    void* p = o.tampons[i].memoire.data();
    g_maps[p] = {fd, i};
    return p;
}

int departage(void* addr)
{
    std::lock_guard<std::mutex> lock(g_m);
    auto it = g_maps.find(addr);
    const auto [fd, i] = it->second;
    g_maps.erase(it);
    auto o = g_fds.find(fd);
    if (o == g_fds.end() || i >= o->second.tampons.size()) {
        faute("munmap d'un tampon dont le descripteur est fermé");
        return 0;
    }
    o->second.tampons[i].partage = false;
    return 0;
}

int attend(pollfd* p, int timeout)
{
    const auto fin = Clock::now() + std::chrono::milliseconds(timeout < 0 ? 1000000 : timeout);
    for (;;) {
        {
            std::lock_guard<std::mutex> lock(g_m);
            auto it = g_fds.find(p->fd);
            if (it == g_fds.end()) {
                p->revents = POLLNVAL;
                return 1;
            }
            Ouvert& o = it->second;
            const Camera& c = *o.cam;
            if (c.debrancheApres >= 0 && o.servies >= c.debrancheApres) {
                p->revents = POLLERR | POLLHUP;
                return 1;
            }
            if (!o.flux) {
                p->revents = POLLERR;
                return 1;
            }
            produit(o);
            if (!o.prets.empty() || (c.enodevApres >= 0 && o.servies >= c.enodevApres)) {
                p->revents = POLLIN | POLLRDNORM;
                return 1;
            }
        }
        if (Clock::now() >= fin) {
            p->revents = 0;
            return 0;
        }
        std::this_thread::sleep_for(std::chrono::microseconds(500));
    }
}

}  // namespace faux

extern "C" {
int __wrap_open(const char* path, int flags, ...)
{
    int mode = 0;
    if (flags & (O_CREAT | O_TMPFILE)) {
        va_list ap;
        va_start(ap, flags);
        mode = va_arg(ap, int);
        va_end(ap);
    }
    if (faux::estFaux(path)) {
        if ((flags & O_ACCMODE) != O_RDWR || !(flags & O_NONBLOCK) || !(flags & O_CLOEXEC)) faux::faute("open sans O_RDWR | O_NONBLOCK | O_CLOEXEC");
        return faux::ouvre(path);
    }
    return __real_open(path, flags, mode);
}
int __wrap_close(int fd) { return fd >= 900 ? faux::ferme(fd) : __real_close(fd); }
int __wrap_ioctl(int fd, unsigned long request, ...)
{
    va_list ap;
    va_start(ap, request);
    void* arg = va_arg(ap, void*);
    va_end(ap);
    return fd >= 900 ? faux::controle(fd, request, arg) : __real_ioctl(fd, request, arg);
}
void* __wrap_mmap(void* addr, size_t length, int prot, int flags, int fd, off_t offset)
{
    if (fd >= 900) {
        if (addr || prot != (PROT_READ | PROT_WRITE) || flags != MAP_SHARED) faux::faute("mmap d'un tampon sans PROT_READ | PROT_WRITE et MAP_SHARED");
        return faux::partage(length, fd, offset);
    }
    return __real_mmap(addr, length, prot, flags, fd, offset);
}
int __wrap_munmap(void* addr, size_t length)
{
    {
        std::lock_guard<std::mutex> lock(faux::g_m);
        if (!faux::g_maps.count(addr)) return __real_munmap(addr, length);
    }
    return faux::departage(addr);
}
int __wrap_poll(pollfd* fds, nfds_t n, int timeout)
{
    if (n == 1 && fds[0].fd >= 900) return faux::attend(fds, timeout);
    return __real_poll(fds, n, timeout);
}
}

// ====================================================================================================
// Les parties
// ====================================================================================================

namespace {

using namespace faux;
using fl::vid::Failure;

int g_checks = 0;
bool g_echec = false;

void check(bool cond, const std::string& what)
{
    ++g_checks;
    if (!cond) {
        std::printf("ÉCHEC : %s\n", what.c_str());
        g_echec = true;
    }
}

void noeud(const std::string& nom, const Camera& c)
{
    g_cameras[nom] = c;
    const std::string chemin = g_dir + "/" + nom;
    if (FILE* f = std::fopen(chemin.c_str(), "w")) std::fclose(f);
}

void nettoie()
{
    std::lock_guard<std::mutex> lock(g_m);
    g_cameras.clear();
}

std::uint32_t pixelDe(const std::string& s)
{
    std::string t = s;
    while (t.size() < 4) t += ' ';
    return v4l2_fourcc(t[0], t[1], t[2], t[3]);
}

Format discret(std::uint32_t pixel, std::vector<Taille> tailles, std::vector<Intervalle> iv)
{
    Format f;
    f.pixel = pixel;
    f.tailles = std::move(tailles);
    f.intervalles = std::move(iv);
    return f;
}

std::string decrit(const fl::vid::CameraFormat& f)
{
    char b[96];
    std::snprintf(b, sizeof b, "%s %dx%d %.2f", f.pixel.c_str(), f.width, f.height, f.fps);
    return b;
}

// Ce que la caméra ouverte dit d'elle-même, ou le message de son refus.
std::string essaie(const std::string& which, int w, int h, double fps)
{
    try {
        auto cam = fl::vid::openCamera(which, w, h, fps);
        const std::string s = cam->info().name + " | " + cam->info().id.substr(g_dir.size() + 1) + " | " + decrit(cam->format());
        cam->close();
        return s;
    } catch (const Failure& e) {
        return std::string("refus : ") + e.what();
    }
}

void bilan()
{
    {
        std::lock_guard<std::mutex> lock(g_m);
        check(g_fds.empty(), "tous les descripteurs fermés (" + std::to_string(g_fds.size()) + " encore ouverts)");
        check(g_maps.empty(), "tous les tampons rendus (" + std::to_string(g_maps.size()) + " encore partagés)");
        for (const std::string& f : g_fautes) check(false, "discipline : " + f);
        g_fautes.clear();
    }
}

// --- liste : les nœuds, ceux qui sont des caméras, dans l'ordre ; le choix d'une caméra -----------------------------

void partieListe()
{
    Camera usb;
    usb.carte = "Caméra USB";
    usb.formats = {discret(V4L2_PIX_FMT_YUYV, {{640, 480}}, {{1, 30}})};
    noeud("video0", usb);
    Camera meta = usb;   // le second nœud d'une caméra UVC : des métadonnées, pas d'images
    meta.caps = V4L2_CAP_META_CAPTURE | V4L2_CAP_STREAMING;
    meta.physique = V4L2_CAP_VIDEO_CAPTURE | V4L2_CAP_META_CAPTURE | V4L2_CAP_STREAMING;
    noeud("video1", meta);
    Camera integree = usb;
    integree.carte = "Integrated Webcam: Integrated C";
    integree.ancien = true;
    noeud("video2", integree);
    Camera interdite = usb;
    interdite.ouverture = EACCES;
    noeud("video3", interdite);
    Camera hdmi = usb;
    hdmi.carte = std::string(32, 'H');   // un nom qui remplit tout le champ, sans zéro final
    noeud("video10", hdmi);
    Camera sortie = usb;                 // un nœud de sortie (un encodeur, un loopback) : pas une caméra
    sortie.caps = V4L2_CAP_VIDEO_OUTPUT | V4L2_CAP_STREAMING;
    noeud("video4", sortie);
    Camera lecture = usb;                // capture sans streaming (read() seul)
    lecture.caps = V4L2_CAP_VIDEO_CAPTURE | V4L2_CAP_READWRITE;
    noeud("video5", lecture);
    for (const char* autre : {"video", "videoX", "video1234567", "vbi0", "media0"}) noeud(autre, usb);

    const auto liste = fl::vid::listCameras();
    std::string vu;
    for (const auto& c : liste) vu += c.id.substr(g_dir.size() + 1) + "=" + c.name + ";";
    std::printf("liste : %s\n", vu.c_str());
    check(vu == "video0=Caméra USB;video2=Integrated Webcam: Integrated C;video10=" + std::string(32, 'H') + ";", "la liste : " + vu);

    std::printf("vide : %s\n", essaie("", 0, 0, 0).c_str());
    std::printf("n° 1 : %s\n", essaie("1", 0, 0, 0).c_str());
    std::printf("n° 3 : %s\n", essaie("3", 0, 0, 0).c_str());
    std::printf("chemin : %s\n", essaie(g_dir + "/video10", 0, 0, 0).c_str());
    std::printf("nom : %s\n", essaie("integrated", 0, 0, 0).c_str());
    std::printf("inconnue : %s\n", essaie("Logitech", 0, 0, 0).c_str());
    check(essaie("", 0, 0, 0).rfind("Caméra USB | video0 | YUYV 640x480 30.00", 0) == 0, "la première");
    check(essaie("1", 0, 0, 0).rfind("Integrated Webcam: Integrated C | video2", 0) == 0, "le n° 1");
    check(essaie("3", 0, 0, 0) == "refus : pas de caméra n° 3 : 3 caméras, numérotées depuis 0", "le n° 3");
    check(essaie(g_dir + "/video10", 0, 0, 0).rfind(std::string(32, 'H') + " | video10", 0) == 0, "par son chemin");
    check(essaie("WEBCAM", 0, 0, 0).rfind("Integrated", 0) == 0, "une part de son nom, sans la casse");
    check(essaie("Logitech", 0, 0, 0) == "refus : aucune caméra ne s'appelle « Logitech » : « Caméra USB », « Integrated Webcam: Integrated C », « " +
                                             std::string(32, 'H') + " »",
          "une caméra inconnue");
    // Le nœud interdit, désigné par son chemin : il n'est pas dans la liste, mais on dit pourquoi.
    check(essaie(g_dir + "/video3", 0, 0, 0).rfind("refus : accès refusé à « " + g_dir + "/video3 » : l'utilisateur doit être du groupe « video »", 0) == 0,
          "le nœud interdit");
    nettoie();
    const auto aucune = fl::vid::listCameras();
    check(aucune.empty(), "plus de caméra : une liste vide");
    check(essaie("", 0, 0, 0) == "refus : aucune caméra n'est branchée (« Lister les caméras » rend une liste vide)", "aucune caméra");
    bilan();
}

// --- choix : le mode le plus proche de la demande ------------------------------------------------------------------

Camera cameraModes(const std::string& nom)
{
    Camera c;
    c.carte = nom;
    if (nom == "c920") {   // une Logitech C920, en bref : YUYV lent aux grandes tailles, MJPEG rapide, H264 illisible
        c.formats = {discret(V4L2_PIX_FMT_YUYV, {{640, 480}, {1280, 720}, {160, 120}}, {{1, 30}, {1, 15}, {1, 5}}),
                     discret(V4L2_PIX_FMT_H264, {{1920, 1080}, {3840, 2160}}, {{1, 30}}),
                     discret(V4L2_PIX_FMT_MJPEG, {{640, 480}, {1280, 720}, {1920, 1080}}, {{1, 30}, {1, 24}, {1001, 30000}})};
        c.pixelActuel = V4L2_PIX_FMT_YUYV;
        // Le pilote ne donne YUYV 1280 × 720 qu'à 10 i/s au plus : une liste propre à cette taille serait plus juste,
        // mais le choix ne dépend que de l'ordre des critères.
    } else if (nom == "pas") {   // tailles pas à pas, cadence continue
        Format f;
        f.pixel = V4L2_PIX_FMT_NV12;
        f.pas = true;
        f.sw = {160, 1280, 16, 120, 960, 8};
        f.continu = true;
        f.iv.min = {1, 60};
        f.iv.max = {1, 5};
        f.iv.step = {1, 1};
        c.formats = {f};
        c.pixelActuel = V4L2_PIX_FMT_NV12;
    } else if (nom == "muette") {   // ne dit ni ses tailles ni ses cadences
        c.formats = {discret(V4L2_PIX_FMT_YUYV, {}, {}), discret(V4L2_PIX_FMT_GREY, {}, {})};
        c.taillesMuettes = true;
        c.actuelle = {800, 600};
        c.cadence = {1, 25};
    } else if (nom == "sansparm") {   // pas de V4L2_CAP_TIMEPERFRAME : la cadence de la liste
        c.formats = {discret(V4L2_PIX_FMT_UYVY, {{720, 576}}, {{1, 25}})};
        c.parm = false;
    }
    return c;
}

void partieChoix(const std::string& nom, int w, int h, double fps)
{
    noeud("video0", cameraModes(nom));
    std::printf("%s\n", essaie("", w, h, fps).c_str());
    nettoie();
    bilan();
}

// --- brut : une image d'un format, servie telle quelle, convertie en RVBA ---------------------------------------------

void partieBrut(const std::string& format, int w, int h, const std::string& entree, const std::string& sortie, int marge)
{
    Camera c;
    c.carte = "Brute";
    const std::uint32_t pixel = pixelDe(format);
    c.formats = {discret(pixel, {{w, h}}, {{1, 30}})};
    c.pixelActuel = pixel;
    c.marge = std::uint32_t(marge);
    std::ifstream in(entree, std::ios::binary);
    c.contenu.assign(std::istreambuf_iterator<char>(in), {});
    c.periode = 20000;
    noeud("video0", c);
    try {
        auto cam = fl::vid::openCamera("", w, h, 0);
        fl::img::Raster r;
        std::int64_t number = 0, skipped = 0;
        double seconds = 0;
        const bool ok = cam->next(r, number, seconds, skipped, 2000);
        std::printf("format : %s ; image : %d (%dx%d)\n", decrit(cam->format()).c_str(), ok ? int(number) : 0, r.width, r.height);
        if (ok) {
            std::ofstream out(sortie, std::ios::binary);
            out.write(reinterpret_cast<const char*>(r.rgba.data()), std::streamsize(r.rgba.size()));
        }
        cam->close();
    } catch (const Failure& e) {
        std::printf("refus : %s\n", e.what());
    }
    nettoie();
    bilan();
}

// --- cadence : la dernière image, les sautées, l'attente, la fin des images -------------------------------------------

void partieCadence()
{
    Camera c;
    c.carte = "Rapide";
    c.formats = {discret(V4L2_PIX_FMT_YUYV, {{64, 48}}, {{1, 200}})};
    c.periode = 5000;   // 200 images par seconde
    c.arretApres = 80;
    noeud("video0", c);
    auto cam = fl::vid::openCamera("", 0, 0, 0);
    fl::img::Raster r;
    std::int64_t n1 = 0, n2 = 0, n3 = 0, s1 = 0, s2 = 0, s3 = 0;
    double t1 = 0, t2 = 0, t3 = 0;
    check(cam->next(r, n1, t1, s1, 1000), "une première image");
    check(r.width == 64 && r.height == 48 && r.rgba.size() == 64u * 48 * 4, "sa taille");
    std::this_thread::sleep_for(std::chrono::milliseconds(100));
    check(cam->next(r, n2, t2, s2, 1000), "une deuxième");
    std::printf("première : n° %lld, %lld sautées ; après 100 ms : n° %lld, %lld sautées, %.3f s plus tard\n", (long long)n1, (long long)s1,
                (long long)n2, (long long)s2, t2 - t1);
    check(n2 > n1 + 5 && s2 == n2 - n1 - 1, "les images arrivées entre-temps sont sautées, la plus récente rendue");
    check(t2 - t1 >= 0.08 && t2 - t1 < 1.0, "le temps de leur arrivée");
    check(cam->received() >= n2, "reçues");
    // Plus d'image après la 80e : la dernière, puis l'attente qui échoue au bout du délai.
    std::this_thread::sleep_for(std::chrono::milliseconds(500));
    check(cam->next(r, n3, t3, s3, 1000) && n3 == 80, "la dernière, la 80e (" + std::to_string(n3) + ")");
    const auto avant = std::chrono::steady_clock::now();
    const bool rien = !cam->next(r, n3, t3, s3, 150);
    const double attendu = std::chrono::duration<double>(std::chrono::steady_clock::now() - avant).count();
    std::printf("sans image : %s au bout de %.3f s\n", rien ? "rien" : "une image", attendu);
    check(rien && attendu >= 0.14 && attendu < 0.6, "rien de neuf : faux au bout du délai");
    check(!cam->next(r, n3, t3, s3, 0), "délai nul : faux tout de suite");
    const auto f = cam->format();
    check(f.width == 64 && f.height == 48 && f.fps == 200 && f.pixel == "YUYV", "son format : " + decrit(f));
    cam->close();
    try {
        cam->next(r, n3, t3, s3, 100);
        check(false, "fermée, elle ne rend plus rien");
    } catch (const Failure& e) {
        check(std::string(e.what()) == "la caméra « Rapide » est fermée : « Ouvrir une caméra » la rouvre", e.what());
    }
    cam->close();   // une deuxième fois : rien
    cam.reset();
    nettoie();
    bilan();
}

// --- panne : débranchée en route -------------------------------------------------------------------------------------

void partiePanne(const std::string& cas)
{
    Camera c;
    c.carte = "Fragile";
    c.formats = {discret(V4L2_PIX_FMT_YUYV, {{32, 24}}, {{1, 100}})};
    c.periode = 10000;
    if (cas == "pollerr") c.debrancheApres = 5;
    else c.enodevApres = 5;
    noeud("video0", c);
    auto cam = fl::vid::openCamera("", 0, 0, 0);
    fl::img::Raster r;
    std::int64_t n = 0, s = 0, vues = 0;
    double t = 0;
    std::string message;
    try {
        for (int i = 0; i < 100; ++i)
            if (cam->next(r, n, t, s, 1000)) ++vues;
    } catch (const Failure& e) {
        message = e.what();
    }
    std::printf("%s : %lld images, puis « %s »\n", cas.c_str(), (long long)vues, message.c_str());
    check(vues >= 1 && n <= 5, "les images d'avant la panne");
    check(message == "la caméra « Fragile » ne répond plus : débranchée ?", "le message : " + message);
    // L'erreur reste : une autre lecture la redit.
    try {
        cam->next(r, n, t, s, 100);
        check(false, "l'erreur reste");
    } catch (const Failure& e) {
        check(std::string(e.what()) == message, "la même erreur");
    }
    cam->close();
    nettoie();
    bilan();
}

// --- fautes : des images en erreur, abîmées, trop courtes, sautées sans erreur --------------------------------------------

void partieFautes()
{
    for (const char* cas : {"erreur", "courte", "abimee"}) {
        Camera c;
        c.carte = "Bruitée";
        const bool mjpeg = std::string(cas) == "abimee";
        c.formats = {discret(mjpeg ? V4L2_PIX_FMT_MJPEG : V4L2_PIX_FMT_YUYV, {{48, 32}}, {{1, 100}})};
        c.pixelActuel = c.formats[0].pixel;
        c.periode = 4000;
        c.arretApres = 12;
        if (std::string(cas) == "erreur") c.erreurChaque = 2;
        if (std::string(cas) == "courte") c.courteChaque = 3;
        if (mjpeg) c.abimeeChaque = 2;
        noeud("video0", c);
        auto cam = fl::vid::openCamera("", 0, 0, 0);
        std::this_thread::sleep_for(std::chrono::milliseconds(200));
        fl::img::Raster r;
        std::int64_t n = 0, s = 0;
        double t = 0;
        const bool ok = cam->next(r, n, t, s, 1000);
        const long attendues = std::string(cas) == "courte" ? 8 : 6;
        std::printf("%s : %lld images rendues sur 12, %lld reçues\n", cas, ok ? (long long)n : 0LL, (long long)cam->received());
        check(ok && n == attendues && cam->received() == attendues, std::string(cas) + " : les images fautives sont sautées");
        check(r.width == 48 && r.height == 32, std::string(cas) + " : une image entière");
        cam->close();
        nettoie();
        bilan();
    }
}

// --- refus : ce que le pilote refuse, et tout rendu après -----------------------------------------------------------------

void partieRefus(const std::string& cas)
{
    Camera c;
    c.carte = "Rétive";
    c.formats = {discret(V4L2_PIX_FMT_YUYV, {{320, 240}}, {{1, 30}})};
    if (cas == "prise") c.sfmt = EBUSY;   // un autre programme filme : le pilote refuse de changer de format
    if (cas == "acces") c.ouverture = EACCES;
    if (cas == "absente") c.ouverture = ENOENT;
    if (cas == "sansflux") c.caps = V4L2_CAP_VIDEO_CAPTURE | V4L2_CAP_READWRITE;
    if (cas == "illisible") {
        c.formats = {discret(V4L2_PIX_FMT_H264, {{1920, 1080}}, {{1, 30}}), discret(v4l2_fourcc('S', 'G', 'R', 'B'), {{640, 480}}, {})};
        c.pixelActuel = V4L2_PIX_FMT_H264;
    }
    if (cas == "impose") c.impose = V4L2_PIX_FMT_H264, c.formats.push_back(discret(V4L2_PIX_FMT_H264, {{320, 240}}, {{1, 30}}));
    if (cas == "sfmt") c.sfmt = EINVAL;
    if (cas == "memoire") c.accorde = 1;
    if (cas == "usb") c.streamon = ENOSPC;
    if (cas == "streamon") c.streamon = EIO;
    if (cas == "mmap") c.mmapErr = ENOMEM;
    noeud("video0", c);
    std::printf("%s\n", essaie("", 0, 0, 0).c_str());
    if (cas == "acces") {   // désigné par son chemin, à côté d'une caméra permise
        Camera permise = c;
        permise.ouverture = 0;
        noeud("video1", permise);
        std::printf("%s\n", essaie(g_dir + "/video0", 0, 0, 0).c_str());
        std::printf("%s\n", essaie("", 0, 0, 0).c_str());
    }
    nettoie();
    bilan();
}

}  // namespace

int main(int argc, char** argv)
{
    char modele[] = "/tmp/banc_v4l2_XXXXXX";
    if (!::mkdtemp(modele)) return 2;
    g_dir = modele;
    fl::vid::detail::gDeviceDirectory = modele;
    const std::string partie = argc > 1 ? argv[1] : "tout";
    if (partie == "liste" || partie == "tout") partieListe();
    if (partie == "choix") partieChoix(argv[2], std::atoi(argv[3]), std::atoi(argv[4]), std::atof(argv[5]));
    if (partie == "brut") partieBrut(argv[2], std::atoi(argv[3]), std::atoi(argv[4]), argv[5], argv[6], argc > 7 ? std::atoi(argv[7]) : 0);
    if (partie == "cadence" || partie == "tout") partieCadence();
    if (partie == "panne") partiePanne(argv[2]);
    if (partie == "tout") partiePanne("pollerr"), partiePanne("enodev");
    if (partie == "fautes" || partie == "tout") partieFautes();
    if (partie == "refus") partieRefus(argv[2]);
    if (partie == "tout")
        for (const char* cas : {"prise", "acces", "absente", "sansflux", "illisible", "impose", "sfmt", "memoire", "usb", "streamon", "mmap"})
            partieRefus(cas);
    // Le dossier des faux nœuds.
    for (const char* n : {"video0", "video1", "video2", "video3", "video4", "video5", "video10", "video", "videoX", "video1234567", "vbi0", "media0"})
        std::remove((g_dir + "/" + n).c_str());
    ::rmdir(modele);
    std::printf("%s (%d contrôles)\n", g_echec ? "ÉCHEC" : "ok", g_checks);
    return g_echec ? 1 : 0;
}
