// video_avi.cpp — l'AVI d'un programme (Filaire 0.51) : écrit en MJPEG, lu en MJPEG ou non compressé. Voir video_transport.h.
//
// L'écriture suit l'AVI 1.0 et son extension OpenDML (AVI 2.0), comme FFmpeg : un premier segment « RIFF AVI » qui
// reste sous le gigaoctet, avec son index « idx1 » pour les lecteurs anciens, puis des segments « RIFF AVIX » ; chaque
// segment a son index standard « ix00 », que l'index des index « indx » de l'en-tête désigne. Les tailles et les
// nombres d'images s'écrivent à la fermeture.
//
// La lecture prend l'index OpenDML s'il y en a un, sinon « idx1 », sinon parcourt les données (un fichier coupé par un
// arrêt brutal se lit ainsi jusqu'à sa dernière image entière). Chaque taille lue est bornée par celle du fichier.
#include "video_transport.h"

#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <memory>
#include <string>
#include <vector>

namespace fl::vid {

namespace detail {

std::FILE* openFile(const std::string& path, const char* mode)
{
#if defined(_WIN32)
    std::wstring wide;
    for (const char* c = mode; *c; ++c) wide += static_cast<wchar_t>(*c);
    return _wfopen(std::filesystem::u8path(path).wstring().c_str(), wide.c_str());
#else
    return std::fopen(path.c_str(), mode);
#endif
}

}  // namespace detail

namespace {

[[noreturn]] void fail(const std::string& message) { throw Failure(message); }

std::error_code lastError() { return std::error_code(errno ? errno : EIO, std::generic_category()); }

bool seekTo(std::FILE* f, std::int64_t pos)
{
#if defined(_WIN32)
    return _fseeki64(f, pos, SEEK_SET) == 0;
#else
    return fseeko(f, static_cast<off_t>(pos), SEEK_SET) == 0;
#endif
}

constexpr std::uint32_t fourcc(const char* s)
{
    return std::uint32_t(std::uint8_t(s[0])) | (std::uint32_t(std::uint8_t(s[1])) << 8) | (std::uint32_t(std::uint8_t(s[2])) << 16) |
           (std::uint32_t(std::uint8_t(s[3])) << 24);
}

std::string fourccText(std::uint32_t v)
{
    std::string s;
    for (int i = 0; i < 4; ++i) {
        const char c = static_cast<char>((v >> (8 * i)) & 0xFF);
        s += (c >= 32 && c < 127) ? c : '?';
    }
    while (!s.empty() && s.back() == ' ') s.pop_back();
    return s;
}

// Des octets en petit-boutiste.
struct Bytes {
    std::vector<std::uint8_t> v;
    void u8(std::uint32_t x) { v.push_back(static_cast<std::uint8_t>(x)); }
    void u16(std::uint32_t x)
    {
        u8(x & 0xFF);
        u8((x >> 8) & 0xFF);
    }
    void u32(std::uint32_t x)
    {
        u16(x & 0xFFFF);
        u16(x >> 16);
    }
    void u64(std::uint64_t x)
    {
        u32(static_cast<std::uint32_t>(x & 0xFFFFFFFFu));
        u32(static_cast<std::uint32_t>(x >> 32));
    }
    void tag(const char* s) { u32(fourcc(s)); }
    void zeros(std::size_t n) { v.insert(v.end(), n, 0); }
};

std::uint32_t le32(const std::uint8_t* p)
{
    return std::uint32_t(p[0]) | (std::uint32_t(p[1]) << 8) | (std::uint32_t(p[2]) << 16) | (std::uint32_t(p[3]) << 24);
}
std::uint16_t le16(const std::uint8_t* p) { return static_cast<std::uint16_t>(p[0] | (p[1] << 8)); }
std::uint64_t le64(const std::uint8_t* p) { return std::uint64_t(le32(p)) | (std::uint64_t(le32(p + 4)) << 32); }

// Une cadence en fraction rate / scale : 25 → 25/1, 12,5 → 25/2 ; 29,97 (comme 29,970029…) → 30000/1001, et de même
// 23,976, 59,94 : les cadences de la télévision NTSC, qu'on écrit arrondies.
void rational(double fps, std::uint32_t& rate, std::uint32_t& scale)
{
    const double k = std::round(fps * 1001.0 / 1000.0);
    if (k >= 1 && std::fabs(fps - k * 1000.0 / 1001.0) < 0.005 && std::fabs(fps - std::round(fps)) > 1e-6) {
        rate = static_cast<std::uint32_t>(k) * 1000u;
        scale = 1001;
        return;
    }
    scale = 1000;
    rate = static_cast<std::uint32_t>(std::lround(fps * 1000.0));
    std::uint32_t a = rate, b = scale;
    while (b) {
        const std::uint32_t t = a % b;
        a = b;
        b = t;
    }
    if (a > 1) {
        rate /= a;
        scale /= a;
    }
}

// ------------------------------------------------------------------------------------------------------------------
// Écriture
// ------------------------------------------------------------------------------------------------------------------

// La disposition de l'en-tête, fixe : les tailles s'y récrivent à la fermeture.
constexpr std::int64_t kAvih = 32;                           // les données de « avih » (56 octets)
constexpr std::int64_t kStrh = 108;                          // celles de « strh » (56)
constexpr std::int64_t kStrf = 172;                          // celles de « strf » (40)
constexpr std::int64_t kIndx = 220;                          // celles de « indx » : 24 + 16 × kSuperEntries
constexpr std::uint32_t kSuperEntries = 256;                 // 256 segments d'un gigaoctet au plus
constexpr std::int64_t kOdml = kIndx + 24 + 16 * kSuperEntries;   // « LIST odml »
constexpr std::int64_t kDmlh = kOdml + 20;                   // les données de « dmlh » (248)
constexpr std::int64_t kHeaderEnd = kDmlh + 248;             // fin de « LIST hdrl »
// Un segment RIFF reste sous le gigaoctet. Les essais le réduisent (-DFL_AVI_SEGMENT_LIMIT=…) pour essayer l'OpenDML.
#ifndef FL_AVI_SEGMENT_LIMIT
#define FL_AVI_SEGMENT_LIMIT (std::int64_t(1) << 30)
#endif
constexpr std::int64_t kSegmentLimit = FL_AVI_SEGMENT_LIMIT;

class AviWriter : public VideoWriter {
public:
    AviWriter(const std::string& path, double fps, int quality) : path_(path), fps_(fps), quality_(quality)
    {
        if (!(fps >= 0.01 && fps <= 1000)) fail("la cadence d'une vidéo va de 0,01 à 1000 images par seconde");
        if (quality < 1 || quality > 100) fail("la qualité d'une vidéo va de 1 à 100");
        errno = 0;
        file_ = detail::openFile(path, "wb");
        if (!file_) throw FileFailure("impossible de créer la vidéo", path, lastError());
        // L'en-tête, rempli à la fermeture ; puis le premier segment.
        Bytes h;
        h.tag("RIFF");
        h.u32(0);
        h.tag("AVI ");
        h.tag("LIST");
        h.u32(static_cast<std::uint32_t>(kHeaderEnd - 20));
        h.tag("hdrl");
        h.tag("avih");
        h.u32(56);
        h.zeros(56);
        h.tag("LIST");
        h.u32(static_cast<std::uint32_t>(kOdml - 96));
        h.tag("strl");
        h.tag("strh");
        h.u32(56);
        h.zeros(56);
        h.tag("strf");
        h.u32(40);
        h.zeros(40);
        h.tag("indx");
        h.u32(24 + 16 * kSuperEntries);
        h.zeros(24 + 16 * kSuperEntries);
        h.tag("LIST");
        h.u32(4 + 8 + 248);
        h.tag("odml");
        h.tag("dmlh");
        h.u32(248);
        h.zeros(248);
        if (static_cast<std::int64_t>(h.v.size()) != kHeaderEnd) fail("en-tête AVI mal formé");
        write(h.v.data(), h.v.size());
        startSegment();
    }
    ~AviWriter() override
    {
        try {
            close();
        } catch (...) {
            // Un destructeur ne lève pas : la vidéo reste ce qu'elle était, que l'index d'un lecteur peut reconstruire.
        }
        if (file_) std::fclose(file_);
    }

    void add(const Raster& image) override
    {
        if (closed_) fail("la vidéo « " + path_ + " » est fermée : « Créer une vidéo » en ouvre une nouvelle");
        if (broken_) fail("la vidéo « " + path_ + " » n'a pas pu être écrite jusqu'au bout : elle n'accepte plus d'image");
        if (image.width <= 0 || image.height <= 0) fail("l'image est vide : aucun bloc ne l'a encore produite");
        if (frames_ == 0) {
            width_ = image.width;
            height_ = image.height;
        } else if (image.width != width_ || image.height != height_) {
            fail("les images d'une vidéo ont toutes la même taille : " + std::to_string(width_) + " × " + std::to_string(height_) +
                 " comme la première, et non " + std::to_string(image.width) + " × " + std::to_string(image.height) +
                 " (« Redimensionner » de la famille Image)");
        }
        const std::vector<std::uint8_t> jpeg = fl::img::encodeJpeg(image, quality_);
        const std::int64_t chunk = 8 + static_cast<std::int64_t>(jpeg.size() + (jpeg.size() & 1));
        // Le segment, son index et celui des lecteurs anciens restent sous le gigaoctet ; sinon, un segment de plus.
        const std::int64_t indexes = 32 + 8 * static_cast<std::int64_t>(entries_.size() + 1) + (segment_ == 0 ? 8 + 16 * static_cast<std::int64_t>(entries_.size() + 1) : 0);
        if (!entries_.empty() && (end_ - riff_) + chunk + indexes > kSegmentLimit) {
            finishSegment();
            startSegment();
        }
        Bytes c;
        c.tag("00dc");
        c.u32(static_cast<std::uint32_t>(jpeg.size()));
        const std::int64_t at = end_;
        write(c.v.data(), c.v.size());
        write(jpeg.data(), jpeg.size());
        if (jpeg.size() & 1) {
            const std::uint8_t pad = 0;
            write(&pad, 1);
        }
        entries_.push_back({static_cast<std::uint32_t>(at - movi_), static_cast<std::uint32_t>(jpeg.size())});
        largest_ = (std::max)(largest_, static_cast<std::uint32_t>(jpeg.size()));
        ++frames_;
        // Dès la première image, l'en-tête dit la piste (MJPEG, sa taille, sa cadence) : un programme arrêté en route
        // laisse une vidéo que les lecteurs savent parcourir sans index.
        if (frames_ == 1) patchHeader();
    }

    std::int64_t frames() const override { return frames_; }
    int width() const override { return width_; }
    int height() const override { return height_; }
    double fps() const override { return fps_; }

    void close() override
    {
        if (closed_ || !file_) return;
        closed_ = true;
        if (broken_) return;
        finishSegment();
        patchHeader();
        const bool flushed = std::fflush(file_) == 0;
        const bool ok = std::fclose(file_) == 0;
        file_ = nullptr;
        if (!flushed || !ok) throw FileFailure("impossible d'écrire la vidéo", path_, lastError());
    }

private:
    struct Entry {
        std::uint32_t offset;   // depuis le « movi » du segment, jusqu'à l'en-tête du bloc
        std::uint32_t size;
    };
    struct Segment {
        std::uint64_t index;    // où est son « ix00 », dans le fichier
        std::uint32_t indexSize;
        std::uint32_t frames;
    };

    void write(const void* data, std::size_t size)
    {
        if (size == 0) return;
        errno = 0;
        if (std::fwrite(data, 1, size, file_) != size) {
            broken_ = true;
            throw FileFailure("impossible d'écrire la vidéo", path_, lastError());
        }
        end_ += static_cast<std::int64_t>(size);
    }
    void writeAt(std::int64_t at, const Bytes& b)
    {
        errno = 0;
        if (!seekTo(file_, at) || std::fwrite(b.v.data(), 1, b.v.size(), file_) != b.v.size()) {
            broken_ = true;
            throw FileFailure("impossible d'écrire la vidéo", path_, lastError());
        }
    }
    void startSegment()
    {
        Bytes s;
        if (segment_ > 0 || end_ != kHeaderEnd) {   // un segment de plus : « RIFF AVIX »
            riff_ = end_;
            s.tag("RIFF");
            s.u32(0);
            s.tag("AVIX");
        } else {
            riff_ = 0;
        }
        list_ = end_ + static_cast<std::int64_t>(s.v.size());
        s.tag("LIST");
        s.u32(0);
        s.tag("movi");
        write(s.v.data(), s.v.size());
        movi_ = list_ + 8;
        entries_.clear();
    }
    void finishSegment()
    {
        // L'index standard du segment, dans son « movi ».
        Bytes ix;
        ix.tag("ix00");
        ix.u32(static_cast<std::uint32_t>(24 + 8 * entries_.size()));
        ix.u16(2);
        ix.u8(0);
        ix.u8(1);   // AVI_INDEX_OF_CHUNKS
        ix.u32(static_cast<std::uint32_t>(entries_.size()));
        ix.tag("00dc");
        ix.u64(static_cast<std::uint64_t>(movi_));
        ix.u32(0);
        for (const Entry& e : entries_) {
            ix.u32(e.offset + 8);   // jusqu'aux données
            ix.u32(e.size);         // chaque image MJPEG est une image clé
        }
        const std::int64_t at = end_;
        write(ix.v.data(), ix.v.size());
        if (segments_.size() >= kSuperEntries) fail("la vidéo « " + path_ + " » dépasse 256 Go");
        segments_.push_back({static_cast<std::uint64_t>(at), static_cast<std::uint32_t>(ix.v.size()), static_cast<std::uint32_t>(entries_.size())});
        // La taille de « LIST movi ».
        Bytes size;
        size.u32(static_cast<std::uint32_t>(end_ - list_ - 8));
        writeAt(list_ + 4, size);
        // Le premier segment a aussi « idx1 », derrière « movi ».
        if (segment_ == 0) {
            if (!seekTo(file_, end_)) throw FileFailure("impossible d'écrire la vidéo", path_, lastError());
            Bytes idx;
            idx.tag("idx1");
            idx.u32(static_cast<std::uint32_t>(16 * entries_.size()));
            for (const Entry& e : entries_) {
                idx.tag("00dc");
                idx.u32(0x10);   // AVIIF_KEYFRAME
                idx.u32(e.offset);
                idx.u32(e.size);
            }
            write(idx.v.data(), idx.v.size());
            firstFrames_ = static_cast<std::uint32_t>(entries_.size());
        }
        // La taille du segment RIFF.
        Bytes riff;
        riff.u32(static_cast<std::uint32_t>(end_ - riff_ - 8));
        writeAt(riff_ + 4, riff);
        if (!seekTo(file_, end_)) throw FileFailure("impossible d'écrire la vidéo", path_, lastError());
        ++segment_;
    }
    void patchHeader()
    {
        std::uint32_t rate = 0, scale = 0;
        rational(fps_, rate, scale);
        const std::uint32_t total = static_cast<std::uint32_t>((std::min)(frames_, std::int64_t(0xFFFFFFFF)));
        const std::uint32_t buffer = largest_ + 8;
        Bytes avih;
        avih.u32(static_cast<std::uint32_t>(std::lround(1e6 / fps_)));
        avih.u32(static_cast<std::uint32_t>((std::min)(4294967295.0, std::ceil(double(largest_) * fps_))));
        avih.u32(0);
        avih.u32(0x10 | 0x100);   // AVIF_HASINDEX | AVIF_ISINTERLEAVED
        avih.u32(firstFrames_);   // les images du premier segment, comme le veut OpenDML
        avih.u32(0);
        avih.u32(1);
        avih.u32(buffer);
        avih.u32(static_cast<std::uint32_t>(width_));
        avih.u32(static_cast<std::uint32_t>(height_));
        avih.zeros(16);
        writeAt(kAvih, avih);
        Bytes strh;
        strh.tag("vids");
        strh.tag("MJPG");
        strh.u32(0);
        strh.u16(0);
        strh.u16(0);
        strh.u32(0);
        strh.u32(scale);
        strh.u32(rate);
        strh.u32(0);
        strh.u32(total);
        strh.u32(buffer);
        strh.u32(0xFFFFFFFFu);
        strh.u32(0);
        strh.u16(0);
        strh.u16(0);
        strh.u16(static_cast<std::uint32_t>(width_));
        strh.u16(static_cast<std::uint32_t>(height_));
        writeAt(kStrh, strh);
        Bytes strf;
        strf.u32(40);
        strf.u32(static_cast<std::uint32_t>(width_));
        strf.u32(static_cast<std::uint32_t>(height_));
        strf.u16(1);
        strf.u16(24);
        strf.tag("MJPG");
        strf.u32(static_cast<std::uint32_t>(width_ * height_ * 3));
        strf.zeros(16);
        writeAt(kStrf, strf);
        Bytes indx;
        indx.u16(4);
        indx.u8(0);
        indx.u8(0);   // AVI_INDEX_OF_INDEXES
        indx.u32(static_cast<std::uint32_t>(segments_.size()));
        indx.tag("00dc");
        indx.zeros(12);
        for (const Segment& s : segments_) {
            indx.u64(s.index);
            indx.u32(s.indexSize);
            indx.u32(s.frames);
        }
        writeAt(kIndx, indx);
        Bytes dmlh;
        dmlh.u32(total);
        writeAt(kDmlh, dmlh);
        if (!seekTo(file_, end_)) throw FileFailure("impossible d'écrire la vidéo", path_, lastError());
    }

    std::string path_;
    double fps_;
    int quality_;
    std::FILE* file_ = nullptr;
    bool closed_ = false, broken_ = false;
    std::int64_t frames_ = 0;
    int width_ = 0, height_ = 0;
    std::uint32_t largest_ = 0;
    std::int64_t end_ = 0;      // la fin du fichier, où l'on écrit
    std::int64_t riff_ = 0;     // le segment RIFF en cours
    std::int64_t list_ = 0;     // son « LIST movi »
    std::int64_t movi_ = 0;     // son « movi », d'où partent les positions de ses blocs
    int segment_ = 0;
    std::uint32_t firstFrames_ = 0;
    std::vector<Entry> entries_;
    std::vector<Segment> segments_;
};

// ------------------------------------------------------------------------------------------------------------------
// Lecture
// ------------------------------------------------------------------------------------------------------------------

enum class Codec { Jpeg, Rgb24, Rgb32 };

bool isMjpeg(std::uint32_t c)
{
    for (const char* name : {"MJPG", "mjpg", "AVRn", "AVDJ", "dmb1", "MJPA", "JPGL", "jpeg", "JPEG", "IJPG", "LJPG"})
        if (c == fourcc(name)) return true;
    return false;
}

class AviReader : public VideoReader {
public:
    AviReader(std::FILE* f, const std::string& path, std::int64_t size) : file_(f), path_(path), size_(size) {}
    ~AviReader() override
    {
        if (file_) std::fclose(file_);
    }

    // Lit la structure ; faux si ce n'est pas un AVI (rien n'a été retenu), unsupported dit un codec que Filaire ne lit pas.
    bool parse(std::string& unsupported)
    {
        std::uint8_t head[12];
        if (!readAt(0, head, 12) || le32(head) != fourcc("RIFF") || le32(head + 8) != fourcc("AVI ")) return false;
        bad_ = "la vidéo « " + path_ + " » est abîmée : ";
        // Les segments : « RIFF AVI », puis « RIFF AVIX ».
        std::int64_t at = 0;
        bool first = true;
        int segments = 0;
        while (at + 12 <= size_ && segments < 100000) {
            std::uint8_t r[12];
            if (!readAt(at, r, 12) || le32(r) != fourcc("RIFF")) break;
            // Une taille nulle : une écriture arrêtée en route ; le segment va jusqu'au bout du fichier.
            const std::uint32_t declared = le32(r + 4);
            if (declared == 0) unfinished_ = true;
            const std::int64_t end = declared == 0 ? size_ : (std::min)(size_, at + 8 + static_cast<std::int64_t>(declared));
            if (!first && le32(r + 8) != fourcc("AVIX")) break;
            walk(at + 12, end, first);
            first = false;
            ++segments;
            at = end + (end & 1);
        }
        if (stream_ < 0) fail(bad_ + "aucune piste vidéo");
        if (!codecKnown_) {
            unsupported = codecName_;
            return false;
        }
        // La valeur absolue en 64 bits : une hauteur de −2³¹ (un en-tête abîmé) n'a pas d'opposé en 32 bits.
        if (width_ <= 0 || height_ == 0 || std::abs(static_cast<std::int64_t>(height_)) > fl::img::kMaxSide || width_ > fl::img::kMaxSide)
            fail(bad_ + "taille d'image impossible (" + std::to_string(width_) + " × " + std::to_string(height_) + ")");
        const char d0 = static_cast<char>('0' + (stream_ / 10) % 10), d1 = static_cast<char>('0' + stream_ % 10);
        const char dc[4] = {d0, d1, 'd', 'c'}, db[4] = {d0, d1, 'd', 'b'};
        chunkDc_ = fourcc(dc);
        chunkDb_ = fourcc(db);
        // L'index : OpenDML, sinon idx1, sinon le parcours des données — seul juste pour une écriture arrêtée en route,
        // dont les index manquent ou ne disent que le début.
        if (!superIndex_.empty() && !unfinished_) readOpenDml();
        if (frames_.empty() && idx1Size_ > 0 && !unfinished_) readIdx1();
        if (frames_.empty())
            for (const auto& m : movis_) scan(m.first, m.second, 0);
        return true;
    }

    int width() const override { return width_; }
    int height() const override { return std::abs(height_); }
    double fps() const override { return fps_; }
    std::int64_t frames() const override { return static_cast<std::int64_t>(frames_.size()); }
    double duration() const override { return fps_ > 0 ? double(frames_.size()) / fps_ : 0.0; }
    std::string codec() const override { return codecName_; }

    bool read(std::int64_t index, Raster& image, std::int64_t& number) override
    {
        if (!file_) fail("la vidéo « " + path_ + " » est fermée");
        if (index < 0) index = next_;
        if (index >= static_cast<std::int64_t>(frames_.size())) return false;
        // Une image vide (une image perdue à l'enregistrement) : la précédente qui ne l'est pas.
        std::int64_t k = index;
        while (k > 0 && frames_[static_cast<std::size_t>(k)].size == 0) --k;
        if (frames_[static_cast<std::size_t>(k)].size == 0) fail(bad_ + "l'image " + std::to_string(index) + " est vide");
        if (k != cachedIndex_) {
            decodeFrame(frames_[static_cast<std::size_t>(k)], cached_);
            cachedIndex_ = k;
        }
        image = cached_;
        number = index;
        next_ = index + 1;
        return true;
    }

    void close() override
    {
        if (file_) std::fclose(file_);
        file_ = nullptr;
    }

private:
    struct Frame {
        std::int64_t pos;   // les données
        std::uint32_t size;
    };

    bool readAt(std::int64_t at, void* out, std::size_t n)
    {
        if (at < 0 || at + static_cast<std::int64_t>(n) > size_) return false;
        if (!seekTo(file_, at)) return false;
        return std::fread(out, 1, n, file_) == n;
    }

    // Les blocs entre at et end : « LIST hdrl », « LIST movi », « idx1 »…
    void walk(std::int64_t at, std::int64_t end, bool first)
    {
        int guard = 0;
        while (at + 8 <= end && ++guard < 1000000) {
            std::uint8_t c[12];
            if (!readAt(at, c, 8)) break;
            const std::uint32_t id = le32(c);
            const std::int64_t len = le32(c + 4);
            const std::int64_t body = at + 8;
            const std::int64_t stop = (std::min)(end, body + len);
            // « LIST movi » de taille nulle : l'écriture s'est arrêtée en route ; les images vont jusqu'au bout.
            if (id == fourcc("LIST") && len == 0 && readAt(body, c + 8, 4) && le32(c + 8) == fourcc("movi")) {
                movis_.push_back({body + 4, end});
                unfinished_ = true;
                break;
            }
            if (id == fourcc("LIST") && len >= 4 && readAt(body, c + 8, 4)) {
                const std::uint32_t kind = le32(c + 8);
                if (kind == fourcc("hdrl") && first) walkHeader(body + 4, stop);
                else if (kind == fourcc("movi")) movis_.push_back({body + 4, stop});
            } else if (id == fourcc("idx1") && first) {
                idx1Pos_ = body;
                idx1Size_ = stop - body;
            }
            if (len == 0 && id == 0) break;   // des zéros : la fin d'un fichier coupé
            at = body + len + (len & 1);
        }
        if (first && !movis_.empty()) firstMovi_ = movis_.front().first - 4;
    }

    void walkHeader(std::int64_t at, std::int64_t end)
    {
        int guard = 0, streams = 0;
        while (at + 8 <= end && ++guard < 10000) {
            std::uint8_t c[12];
            if (!readAt(at, c, 8)) break;
            const std::uint32_t id = le32(c);
            const std::int64_t len = le32(c + 4);
            const std::int64_t body = at + 8;
            const std::int64_t stop = (std::min)(end, body + len);
            if (id == fourcc("avih") && len >= 40) {
                std::uint8_t a[40];
                if (readAt(body, a, 40)) microseconds_ = le32(a);
            } else if (id == fourcc("LIST") && len >= 4 && readAt(body, c + 8, 4) && le32(c + 8) == fourcc("strl")) {
                walkStream(body + 4, stop, streams++);
            }
            at = body + len + (len & 1);
        }
    }

    void walkStream(std::int64_t at, std::int64_t end, int number)
    {
        bool video = false;
        std::uint32_t rate = 0, scale = 0;
        int guard = 0;
        while (at + 8 <= end && ++guard < 1000) {
            std::uint8_t c[8];
            if (!readAt(at, c, 8)) break;
            const std::uint32_t id = le32(c);
            const std::int64_t len = le32(c + 4);
            const std::int64_t body = at + 8;
            if (id == fourcc("strh") && len >= 48) {
                std::uint8_t h[48];
                if (!readAt(body, h, 48)) break;
                video = le32(h) == fourcc("vids") && stream_ < 0;
                scale = le32(h + 20);
                rate = le32(h + 24);
            } else if (id == fourcc("strf") && len >= 40 && video) {
                std::uint8_t b[40];
                if (!readAt(body, b, 40)) break;
                stream_ = number;
                width_ = static_cast<std::int32_t>(le32(b + 4));
                height_ = static_cast<std::int32_t>(le32(b + 8));
                bits_ = le16(b + 14);
                const std::uint32_t compression = le32(b + 16);
                if (isMjpeg(compression)) {
                    codec_ = Codec::Jpeg;
                    codecKnown_ = true;
                    codecName_ = "MJPG";
                } else if (compression == 0 && (bits_ == 24 || bits_ == 32)) {
                    codec_ = bits_ == 24 ? Codec::Rgb24 : Codec::Rgb32;
                    codecKnown_ = true;
                    codecName_ = bits_ == 24 ? "RVB 24 bits" : "RVB 32 bits";
                } else {
                    codecName_ = compression == 0 ? "RVB " + std::to_string(bits_) + " bits" : fourccText(compression);
                }
                if (rate > 0 && scale > 0) fps_ = double(rate) / double(scale);
                else if (microseconds_ > 0) fps_ = 1e6 / double(microseconds_);
            } else if (id == fourcc("indx") && len >= 24 && video) {
                readSuperIndex(body, (std::min)(end, body + len));
            }
            at = body + len + (len & 1);
        }
    }

    void readSuperIndex(std::int64_t at, std::int64_t end)
    {
        std::uint8_t h[24];
        if (!readAt(at, h, 24)) return;
        const int longs = le16(h);
        const int type = h[3];
        const std::uint32_t count = le32(h + 4);
        if (type == 0 && longs == 4) {   // AVI_INDEX_OF_INDEXES
            for (std::uint32_t i = 0; i < count && at + 24 + 16 * std::int64_t(i + 1) <= end; ++i) {
                std::uint8_t e[16];
                if (!readAt(at + 24 + 16 * std::int64_t(i), e, 16)) break;
                superIndex_.push_back(static_cast<std::int64_t>(le64(e)));
            }
        } else if (type == 1 && longs == 2) {   // l'index des blocs, directement
            superIndex_.push_back(at - 8);
        }
    }

    void readOpenDml()
    {
        for (const std::int64_t at : superIndex_) {
            std::uint8_t h[32];
            if (!readAt(at, h, 32)) continue;
            const std::int64_t len = le32(h + 4);
            if (le16(h + 8) != 2 || h[11] != 1) continue;   // wLongsPerEntry 2, AVI_INDEX_OF_CHUNKS
            const std::uint32_t count = le32(h + 12);
            const std::int64_t base = static_cast<std::int64_t>(le64(h + 20));
            if (24 + 8 * std::int64_t(count) > len || at + 8 + len > size_) continue;
            std::vector<std::uint8_t> e(static_cast<std::size_t>(8) * count);
            if (!e.empty() && !readAt(at + 32, e.data(), e.size())) continue;
            for (std::uint32_t i = 0; i < count; ++i) {
                const std::int64_t pos = base + le32(&e[8 * std::size_t(i)]);
                const std::uint32_t size = le32(&e[8 * std::size_t(i) + 4]) & 0x7FFFFFFFu;
                if (pos < 0 || pos + size > size_) fail(bad_ + "l'index OpenDML désigne des données hors du fichier");
                frames_.push_back({pos, size});
            }
        }
    }

    void readIdx1()
    {
        const std::size_t n = static_cast<std::size_t>(idx1Size_ / 16);
        std::vector<std::uint8_t> e(n * 16);
        if (n == 0 || !readAt(idx1Pos_, e.data(), e.size())) return;
        // Les positions partent du mot « movi » (le plus souvent) ou du début du fichier : la première image le dit.
        std::int64_t base = -1;
        for (std::size_t i = 0; i < n; ++i) {
            const std::uint32_t id = le32(&e[16 * i]);
            if (id != chunkDc_ && id != chunkDb_) continue;
            const std::int64_t off = le32(&e[16 * i + 8]);
            std::uint8_t c[4];
            if (firstMovi_ >= 0 && readAt(firstMovi_ + off, c, 4) && le32(c) == id) base = firstMovi_;
            else if (readAt(off, c, 4) && le32(c) == id) base = 0;
            else return;   // un index qu'on ne sait pas lire : le parcours des données le remplace
            break;
        }
        if (base < 0) return;
        for (std::size_t i = 0; i < n; ++i) {
            const std::uint32_t id = le32(&e[16 * i]);
            if (id != chunkDc_ && id != chunkDb_) continue;
            const std::int64_t header = base + le32(&e[16 * i + 8]);
            const std::uint32_t size = le32(&e[16 * i + 12]);
            if (header < 0 || header + 8 + size > size_) fail(bad_ + "l'index « idx1 » désigne des données hors du fichier");
            frames_.push_back({header + 8, size});
        }
    }

    // Les blocs de la piste dans « movi », sous-listes « rec » comprises.
    void scan(std::int64_t at, std::int64_t end, int depth)
    {
        while (at + 8 <= end) {
            std::uint8_t c[12];
            if (!readAt(at, c, 8)) return;
            const std::uint32_t id = le32(c);
            const std::int64_t len = le32(c + 4);
            if (id == fourcc("LIST") && depth < 4 && len >= 4) {
                scan(at + 12, (std::min)(end, at + 8 + len), depth + 1);
            } else if (id == chunkDc_ || id == chunkDb_) {
                if (at + 8 + len > size_) return;   // la dernière image, coupée : on s'arrête avant
                frames_.push_back({at + 8, static_cast<std::uint32_t>(len)});
            } else if (id == 0 && len == 0) {
                return;
            }
            at += 8 + len + (len & 1);
        }
    }

    void decodeFrame(const Frame& f, Raster& out)
    {
        if (f.size > (1u << 30)) fail(bad_ + "une image de plus d'un gigaoctet");
        std::vector<std::uint8_t> data(f.size);
        if (!readAt(f.pos, data.data(), data.size())) {
            if (f.pos + std::int64_t(f.size) > size_) fail(bad_ + "une image dépasse la fin du fichier");
            throw FileFailure("impossible de lire la vidéo", path_, lastError());
        }
        if (codec_ == Codec::Jpeg) {
            // Quelques octets avant le début de l'image JPEG (FF D8) sont tolérés.
            std::size_t start = 0;
            while (start + 1 < data.size() && start < 64 && !(data[start] == 0xFF && data[start + 1] == 0xD8)) ++start;
            if (start + 1 >= data.size() || start >= 64) fail(bad_ + "une image n'est pas du JPEG");
            try {
                out = fl::img::decodeJpeg(data.data() + start, data.size() - start);
            } catch (const fl::img::Failure& e) {
                fail(bad_ + "une image JPEG illisible (" + e.what() + ")");
            }
            if (out.width != width_ || out.height != std::abs(height_)) {
                // Une taille différente de l'en-tête : celle de l'image l'emporte, comme chez les lecteurs courants.
                width_ = out.width;
                height_ = out.height;
            }
            return;
        }
        const int w = width_, h = std::abs(height_);
        const int bytes = codec_ == Codec::Rgb24 ? 3 : 4;
        const std::size_t stride = ((static_cast<std::size_t>(w) * static_cast<std::size_t>(bytes) * 8 + 31) / 32) * 4;
        if (data.size() < stride * static_cast<std::size_t>(h)) fail(bad_ + "une image non compressée trop courte");
        out.width = w;
        out.height = h;
        out.rgba.assign(static_cast<std::size_t>(w) * static_cast<std::size_t>(h) * 4, 255);
        for (int y = 0; y < h; ++y) {
            const int row = height_ > 0 ? h - 1 - y : y;   // de bas en haut, sauf une hauteur négative
            const std::uint8_t* src = &data[stride * static_cast<std::size_t>(row)];
            std::uint8_t* dst = &out.rgba[static_cast<std::size_t>(y) * static_cast<std::size_t>(w) * 4];
            for (int x = 0; x < w; ++x) {
                dst[4 * x] = src[bytes * x + 2];
                dst[4 * x + 1] = src[bytes * x + 1];
                dst[4 * x + 2] = src[bytes * x];
            }
        }
    }

    std::FILE* file_;
    std::string path_;
    std::int64_t size_;
    std::string bad_;
    int stream_ = -1;
    std::int32_t width_ = 0, height_ = 0;
    int bits_ = 0;
    double fps_ = 25;   // une vidéo qui ne dit sa cadence ni dans « strh » ni dans « avih » : 25 i/s, comme FFmpeg
    std::uint32_t microseconds_ = 0;
    Codec codec_ = Codec::Jpeg;
    bool codecKnown_ = false;
    std::string codecName_;
    std::uint32_t chunkDc_ = 0, chunkDb_ = 0;
    std::vector<std::pair<std::int64_t, std::int64_t>> movis_;
    std::int64_t firstMovi_ = -1;   // le mot « movi » du premier segment, d'où partent les positions d'« idx1 »
    bool unfinished_ = false;       // une taille nulle : l'écriture s'est arrêtée en route
    std::int64_t idx1Pos_ = 0, idx1Size_ = 0;
    std::vector<std::int64_t> superIndex_;
    std::vector<Frame> frames_;
    std::int64_t next_ = 0;
    std::int64_t cachedIndex_ = -1;
    Raster cached_;
};

}  // namespace

std::unique_ptr<VideoWriter> createVideo(const std::string& path, double fps, int quality)
{
    return std::make_unique<AviWriter>(path, fps, quality);
}

namespace detail {

std::unique_ptr<VideoReader> openAvi(const std::string& path, std::string& unsupported)
{
    errno = 0;
    std::FILE* f = openFile(path, "rb");
    if (!f) throw FileFailure("impossible d'ouvrir la vidéo", path, lastError());
    std::int64_t size = -1;
#if defined(_WIN32)
    if (_fseeki64(f, 0, SEEK_END) == 0) size = _ftelli64(f);
#else
    if (fseeko(f, 0, SEEK_END) == 0) size = static_cast<std::int64_t>(ftello(f));
#endif
    if (size < 0) {
        const std::error_code ec = lastError();
        std::fclose(f);
        throw FileFailure("impossible de lire la vidéo", path, ec);
    }
    auto reader = std::make_unique<AviReader>(f, path, size);
    if (!reader->parse(unsupported)) return nullptr;
    return reader;
}

}  // namespace detail

}  // namespace fl::vid
