// image_codecs.cpp — les codecs et les traitements de l'image (Filaire 0.50) : PNG (avec inflate et deflate), BMP,
// JPEG (classique et progressif en lecture, classique en écriture), et les traitements de fl::img.
//
// Rien d'autre que la bibliothèque standard ; aucun appel au système (les fichiers sont dans image_transport.cpp).
// Les formats suivent leurs normes : PNG (ISO/IEC 15948, RFC 2083), zlib et deflate (RFC 1950 et 1951), JPEG (ITU-T
// T.81, avec JFIF et le marqueur Adobe), BMP (les en-têtes de Windows, du BITMAPCOREHEADER au BITMAPV5HEADER).
#include "image_transport.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <string>
#include <utility>
#include <vector>

namespace fl::img {

namespace {

[[noreturn]] void fail(const std::string& message) { throw Failure(message); }

constexpr double kPi = 3.14159265358979323846;

std::uint8_t clamp8(double v)
{
    if (!(v > 0)) return 0;   // NaN compris
    if (v >= 255) return 255;
    return static_cast<std::uint8_t>(v + 0.5);
}

std::uint8_t clamp8i(int v) { return static_cast<std::uint8_t>(v < 0 ? 0 : v > 255 ? 255 : v); }

std::size_t pixelCount(const Raster& r) { return static_cast<std::size_t>(r.width) * static_cast<std::size_t>(r.height); }

Raster sized(std::int32_t width, std::int32_t height)
{
    const std::string bad = badSize(width, height);
    if (!bad.empty()) fail(bad);
    Raster r;
    r.width = width;
    r.height = height;
    r.rgba.assign(static_cast<std::size_t>(width) * static_cast<std::size_t>(height) * 4, 0);
    return r;
}

std::uint32_t readBE32(const std::uint8_t* p)
{
    return (std::uint32_t(p[0]) << 24) | (std::uint32_t(p[1]) << 16) | (std::uint32_t(p[2]) << 8) | std::uint32_t(p[3]);
}
std::uint16_t readBE16(const std::uint8_t* p) { return static_cast<std::uint16_t>((p[0] << 8) | p[1]); }
std::uint32_t readLE32(const std::uint8_t* p)
{
    return std::uint32_t(p[0]) | (std::uint32_t(p[1]) << 8) | (std::uint32_t(p[2]) << 16) | (std::uint32_t(p[3]) << 24);
}
std::uint16_t readLE16(const std::uint8_t* p) { return static_cast<std::uint16_t>(p[0] | (p[1] << 8)); }

void putBE32(std::vector<std::uint8_t>& out, std::uint32_t v)
{
    out.push_back(static_cast<std::uint8_t>(v >> 24));
    out.push_back(static_cast<std::uint8_t>(v >> 16));
    out.push_back(static_cast<std::uint8_t>(v >> 8));
    out.push_back(static_cast<std::uint8_t>(v));
}
void putBE16(std::vector<std::uint8_t>& out, std::uint32_t v)
{
    out.push_back(static_cast<std::uint8_t>(v >> 8));
    out.push_back(static_cast<std::uint8_t>(v));
}
void putLE32(std::vector<std::uint8_t>& out, std::uint32_t v)
{
    for (int i = 0; i < 4; ++i) out.push_back(static_cast<std::uint8_t>(v >> (8 * i)));
}
void putLE16(std::vector<std::uint8_t>& out, std::uint32_t v)
{
    out.push_back(static_cast<std::uint8_t>(v));
    out.push_back(static_cast<std::uint8_t>(v >> 8));
}

bool opaque(const Raster& r)
{
    for (std::size_t i = 3; i < r.rgba.size(); i += 4)
        if (r.rgba[i] != 255) return false;
    return true;
}

bool gray(const Raster& r)
{
    for (std::size_t i = 0; i < r.rgba.size(); i += 4)
        if (r.rgba[i] != r.rgba[i + 1] || r.rgba[i] != r.rgba[i + 2]) return false;
    return true;
}

// ------------------------------------------------------------------------------------------------------------------
// Inflate (RFC 1951)
// ------------------------------------------------------------------------------------------------------------------

// Les codes de Huffman canoniques : un tableau rapide pour les codes de 9 bits au plus, puis le décodage bit à bit.
struct InflateTable {
    static constexpr int kFast = 9;
    std::uint16_t fast[1 << kFast];   // (longueur << 9) | symbole ; 0 : plus long que 9 bits
    std::uint16_t count[16];
    std::uint16_t symbols[320];
    bool build(const std::uint8_t* lengths, int n)
    {
        std::memset(count, 0, sizeof count);
        std::memset(fast, 0, sizeof fast);
        for (int i = 0; i < n; ++i) count[lengths[i]]++;
        count[0] = 0;
        int left = 1;
        for (int len = 1; len < 16; ++len) {
            left <<= 1;
            left -= count[len];
            if (left < 0) return false;   // trop de codes
        }
        std::uint16_t offs[16];
        offs[1] = 0;
        for (int len = 1; len < 15; ++len) offs[len + 1] = static_cast<std::uint16_t>(offs[len] + count[len]);
        for (int i = 0; i < n; ++i)
            if (lengths[i]) symbols[offs[lengths[i]]++] = static_cast<std::uint16_t>(i);
        // Le tableau rapide : chaque code d'au plus 9 bits, renversé (deflate range les bits du poids faible au fort).
        int code = 0;
        int index = 0;
        for (int len = 1; len <= kFast; ++len) {
            for (int k = 0; k < count[len]; ++k) {
                int rev = 0;
                for (int b = 0; b < len; ++b)
                    if (code & (1 << b)) rev |= 1 << (len - 1 - b);
                for (int fill = rev; fill < (1 << kFast); fill += 1 << len)
                    fast[fill] = static_cast<std::uint16_t>((len << 9) | symbols[index]);
                ++code;
                ++index;
            }
            code <<= 1;
        }
        return true;
    }
};

struct BitReader {
    const std::uint8_t* data;
    std::size_t size;
    std::size_t pos = 0;
    std::uint64_t buffer = 0;
    int bits = 0;
    BitReader(const std::uint8_t* d, std::size_t s) : data(d), size(s) {}
    void refill()
    {
        while (bits <= 56) {
            const std::uint64_t byte = pos < size ? data[pos] : 0;
            ++pos;   // au-delà de la fin : des zéros, vus par overrun()
            buffer |= byte << bits;
            bits += 8;
        }
    }
    bool overrun() const { return pos > size + 8; }
    std::uint32_t need(int n)
    {
        if (bits < n) refill();
        const std::uint32_t v = static_cast<std::uint32_t>(buffer & ((std::uint64_t(1) << n) - 1));
        buffer >>= n;
        bits -= n;
        return v;
    }
    int decode(const InflateTable& t)
    {
        if (bits < 16) refill();
        const std::uint16_t f = t.fast[buffer & ((1u << InflateTable::kFast) - 1)];
        if (f) {
            const int len = f >> 9;
            buffer >>= len;
            bits -= len;
            return f & 511;
        }
        // Plus de 9 bits : le décodage canonique, bit à bit.
        int code = 0, first = 0, index = 0;
        for (int len = 1; len < 16; ++len) {
            code |= static_cast<int>(buffer & 1);
            buffer >>= 1;
            --bits;
            const int count = t.count[len];
            if (code - count < first) return t.symbols[index + (code - first)];
            index += count;
            first += count;
            first <<= 1;
            code <<= 1;
        }
        return -1;
    }
    void alignByte()
    {
        const int drop = bits & 7;
        buffer >>= drop;
        bits -= drop;
    }
};

const std::uint16_t kLengthBase[29] = {3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258};
const std::uint8_t kLengthExtra[29] = {0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0};
const std::uint16_t kDistBase[30] = {1,   2,   3,   4,   5,   7,    9,    13,   17,   25,   33,   49,   65,    97,    129,
                                     193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577};
const std::uint8_t kDistExtra[30] = {0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13};
const std::uint8_t kCodeLengthOrder[19] = {16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15};

// Le flux deflate brut ; expected : la taille attendue (0 si inconnue), qui borne la sortie.
std::vector<std::uint8_t> inflateRaw(const std::uint8_t* data, std::size_t size, std::size_t expected, std::size_t* consumed)
{
    std::vector<std::uint8_t> out;
    out.reserve(expected ? expected : size * 4);
    const std::size_t limit = expected ? expected : static_cast<std::size_t>(kMaxPixels) * 4 + 65536;
    BitReader br(data, size);
    InflateTable fixedLit, fixedDist;
    {
        std::uint8_t l[288];
        for (int i = 0; i < 144; ++i) l[i] = 8;
        for (int i = 144; i < 256; ++i) l[i] = 9;
        for (int i = 256; i < 280; ++i) l[i] = 7;
        for (int i = 280; i < 288; ++i) l[i] = 8;
        fixedLit.build(l, 288);
        std::uint8_t d[30];
        for (int i = 0; i < 30; ++i) d[i] = 5;
        fixedDist.build(d, 30);
    }
    InflateTable lit, dist;
    bool last = false;
    while (!last) {
        last = br.need(1) != 0;
        const std::uint32_t type = br.need(2);
        if (type == 0) {
            br.alignByte();
            const std::uint32_t len = br.need(16);
            const std::uint32_t nlen = br.need(16);
            if ((len ^ 0xFFFF) != nlen) fail("bloc non compressé incohérent");
            for (std::uint32_t i = 0; i < len; ++i) {
                if (out.size() >= limit) fail("plus de données que l'image n'en demande");
                out.push_back(static_cast<std::uint8_t>(br.need(8)));
            }
            if (br.overrun()) fail("données tronquées");
            continue;
        }
        const InflateTable* L = &fixedLit;
        const InflateTable* D = &fixedDist;
        if (type == 2) {
            const int hlit = static_cast<int>(br.need(5)) + 257;
            const int hdist = static_cast<int>(br.need(5)) + 1;
            const int hclen = static_cast<int>(br.need(4)) + 4;
            if (hlit > 286 || hdist > 30) fail("table de Huffman invalide");
            std::uint8_t cl[19] = {};
            for (int i = 0; i < hclen; ++i) cl[kCodeLengthOrder[i]] = static_cast<std::uint8_t>(br.need(3));
            InflateTable clt;
            if (!clt.build(cl, 19)) fail("table des longueurs invalide");
            std::uint8_t lengths[320] = {};
            int n = 0;
            while (n < hlit + hdist) {
                const int sym = br.decode(clt);
                if (sym < 0) fail("code invalide");
                if (sym < 16) lengths[n++] = static_cast<std::uint8_t>(sym);
                else {
                    int repeat = 0;
                    std::uint8_t value = 0;
                    if (sym == 16) {
                        if (n == 0) fail("répétition sans longueur précédente");
                        value = lengths[n - 1];
                        repeat = 3 + static_cast<int>(br.need(2));
                    } else if (sym == 17) repeat = 3 + static_cast<int>(br.need(3));
                    else repeat = 11 + static_cast<int>(br.need(7));
                    if (n + repeat > hlit + hdist) fail("répétition trop longue");
                    while (repeat--) lengths[n++] = value;
                }
                if (br.overrun()) fail("données tronquées");
            }
            if (lengths[256] == 0) fail("pas de code de fin de bloc");
            if (!lit.build(lengths, hlit) || !dist.build(lengths + hlit, hdist)) fail("table de Huffman invalide");
            L = &lit;
            D = &dist;
        } else if (type != 1) fail("type de bloc inconnu");
        for (;;) {
            const int sym = br.decode(*L);
            if (sym < 0) fail("code invalide");
            if (sym < 256) {
                if (out.size() >= limit) fail("plus de données que l'image n'en demande");
                out.push_back(static_cast<std::uint8_t>(sym));
            } else if (sym == 256) break;
            else {
                const int li = sym - 257;
                if (li >= 29) fail("longueur invalide");
                const std::size_t len = kLengthBase[li] + br.need(kLengthExtra[li]);
                const int ds = br.decode(*D);
                if (ds < 0 || ds >= 30) fail("distance invalide");
                const std::size_t d = kDistBase[ds] + br.need(kDistExtra[ds]);
                if (d > out.size()) fail("distance au-delà du début");
                if (out.size() + len > limit) fail("plus de données que l'image n'en demande");
                const std::size_t from = out.size() - d;
                for (std::size_t i = 0; i < len; ++i) out.push_back(out[from + i]);
            }
            if (br.overrun()) fail("données tronquées");
        }
    }
    if (consumed) *consumed = br.pos - static_cast<std::size_t>(br.bits / 8);
    return out;
}

std::uint32_t adler32(const std::uint8_t* data, std::size_t size)
{
    std::uint32_t a = 1, b = 0;
    while (size > 0) {
        const std::size_t n = std::min<std::size_t>(size, 5552);
        for (std::size_t i = 0; i < n; ++i) {
            a += data[i];
            b += a;
        }
        a %= 65521;
        b %= 65521;
        data += n;
        size -= n;
    }
    return (b << 16) | a;
}

// ------------------------------------------------------------------------------------------------------------------
// Deflate : LZ77 par chaînes de hachage, codes de Huffman dynamiques
// ------------------------------------------------------------------------------------------------------------------

struct BitWriter {
    std::vector<std::uint8_t>& out;
    std::uint64_t buffer = 0;
    int bits = 0;
    explicit BitWriter(std::vector<std::uint8_t>& o) : out(o) {}
    void put(std::uint32_t value, int n)
    {
        buffer |= std::uint64_t(value) << bits;
        bits += n;
        while (bits >= 8) {
            out.push_back(static_cast<std::uint8_t>(buffer));
            buffer >>= 8;
            bits -= 8;
        }
    }
    void flush()
    {
        if (bits > 0) out.push_back(static_cast<std::uint8_t>(buffer));
        buffer = 0;
        bits = 0;
    }
};

std::uint32_t reverseBits(std::uint32_t code, int len)
{
    std::uint32_t r = 0;
    for (int i = 0; i < len; ++i)
        if (code & (1u << i)) r |= 1u << (len - 1 - i);
    return r;
}

// Des longueurs de codes de Huffman pour ces fréquences, d'au plus maxBits bits.
void huffmanLengths(const std::vector<std::uint32_t>& freq, int maxBits, std::vector<std::uint8_t>& lengths)
{
    const int n = static_cast<int>(freq.size());
    lengths.assign(static_cast<std::size_t>(n), 0);
    std::vector<int> used;
    for (int i = 0; i < n; ++i)
        if (freq[static_cast<std::size_t>(i)]) used.push_back(i);
    if (used.empty()) return;
    if (used.size() == 1) {
        lengths[static_cast<std::size_t>(used[0])] = 1;
        return;
    }
    // L'arbre de Huffman, par deux files triées (feuilles puis nœuds internes).
    std::sort(used.begin(), used.end(), [&](int a, int b) { return freq[static_cast<std::size_t>(a)] < freq[static_cast<std::size_t>(b)] || (freq[static_cast<std::size_t>(a)] == freq[static_cast<std::size_t>(b)] && a < b); });
    const std::size_t m = used.size();
    std::vector<std::uint64_t> weight(2 * m);
    std::vector<int> parent(2 * m, -1);
    for (std::size_t i = 0; i < m; ++i) weight[i] = freq[static_cast<std::size_t>(used[i])];
    std::size_t leaf = 0, inner = m, next = m;
    auto take = [&]() -> std::size_t {
        if (leaf < m && (inner >= next || weight[leaf] <= weight[inner])) return leaf++;
        return inner++;
    };
    while (next < 2 * m - 1) {
        const std::size_t a = take();
        const std::size_t b = take();
        weight[next] = weight[a] + weight[b];
        parent[a] = static_cast<int>(next);
        parent[b] = static_cast<int>(next);
        ++next;
    }
    std::vector<int> depth(2 * m, 0);
    for (std::size_t i = 2 * m - 2; i-- > 0;) depth[i] = depth[static_cast<std::size_t>(parent[i])] + 1;
    // Les longueurs bornées à maxBits (comme miniz) : on compte par longueur, puis on rééquilibre l'inégalité de Kraft.
    std::vector<int> counts(64, 0);
    for (std::size_t i = 0; i < m; ++i) counts[static_cast<std::size_t>((std::min)(depth[i], 63))]++;
    for (int l = maxBits + 1; l < 64; ++l) {
        counts[static_cast<std::size_t>(maxBits)] += counts[static_cast<std::size_t>(l)];
        counts[static_cast<std::size_t>(l)] = 0;
    }
    std::uint64_t total = 0;
    for (int l = 1; l <= maxBits; ++l) total += std::uint64_t(counts[static_cast<std::size_t>(l)]) << (maxBits - l);
    while (total != (std::uint64_t(1) << maxBits)) {
        counts[static_cast<std::size_t>(maxBits)]--;
        for (int l = maxBits - 1; l > 0; --l)
            if (counts[static_cast<std::size_t>(l)]) {
                counts[static_cast<std::size_t>(l)]--;
                counts[static_cast<std::size_t>(l + 1)] += 2;
                break;
            }
        --total;
    }
    // Les plus fréquents reçoivent les codes les plus courts.
    std::size_t k = m;
    for (int l = 1; l <= maxBits; ++l)
        for (int c = 0; c < counts[static_cast<std::size_t>(l)]; ++c) lengths[static_cast<std::size_t>(used[--k])] = static_cast<std::uint8_t>(l);
}

void canonicalCodes(const std::vector<std::uint8_t>& lengths, std::vector<std::uint32_t>& codes)
{
    codes.assign(lengths.size(), 0);
    int count[16] = {};
    for (std::uint8_t l : lengths) count[l]++;
    count[0] = 0;
    int next[16] = {};
    int code = 0;
    for (int len = 1; len < 16; ++len) {
        code = (code + count[len - 1]) << 1;
        next[len] = code;
    }
    for (std::size_t i = 0; i < lengths.size(); ++i)
        if (lengths[i]) codes[i] = reverseBits(static_cast<std::uint32_t>(next[lengths[i]]++), lengths[i]);
}

int lengthCode(int len)
{
    int i = 28;
    while (kLengthBase[i] > len) --i;
    return i;
}
int distCode(int d)
{
    int i = 29;
    while (kDistBase[i] > d) --i;
    return i;
}

struct Token {
    std::uint16_t lit;    // < 256 : un octet ; sinon la longueur d'une copie (3 à 258)
    std::uint16_t dist;   // la distance d'une copie, 0 pour un octet
};

void writeBlock(BitWriter& bw, const std::vector<Token>& tokens, bool last)
{
    std::vector<std::uint32_t> lf(286, 0), df(30, 0);
    for (const Token& t : tokens) {
        if (t.dist == 0) lf[t.lit]++;
        else {
            lf[static_cast<std::size_t>(257 + lengthCode(t.lit))]++;
            df[static_cast<std::size_t>(distCode(t.dist))]++;
        }
    }
    lf[256] = 1;
    // Au moins deux symboles par arbre : un code d'un seul symbole est incomplet, que des lecteurs refusent.
    int usedLit = 0, usedDist = 0;
    for (std::uint32_t v : lf) usedLit += v ? 1 : 0;
    for (std::uint32_t v : df) usedDist += v ? 1 : 0;
    if (usedLit < 2) lf[0] = 1;   // seul le code de fin est employé : le symbole 0 l'accompagne
    if (usedDist == 0) df[0] = df[1] = 1;
    else if (usedDist == 1) {
        if (df[0] == 0) df[0] = 1;
        else df[1] = 1;
    }
    std::vector<std::uint8_t> ll, dl;
    huffmanLengths(lf, 15, ll);
    huffmanLengths(df, 15, dl);
    int hlit = 286;
    while (hlit > 257 && ll[static_cast<std::size_t>(hlit - 1)] == 0) --hlit;
    int hdist = 30;
    while (hdist > 1 && dl[static_cast<std::size_t>(hdist - 1)] == 0) --hdist;
    // Les longueurs, par plages (16, 17, 18).
    std::vector<std::uint8_t> all(ll.begin(), ll.begin() + hlit);
    all.insert(all.end(), dl.begin(), dl.begin() + hdist);
    std::vector<std::pair<int, int>> runs;   // (symbole, bits en plus)
    for (std::size_t i = 0; i < all.size();) {
        const std::uint8_t v = all[i];
        std::size_t j = i + 1;
        while (j < all.size() && all[j] == v) ++j;
        std::size_t run = j - i;
        if (v == 0) {
            while (run >= 11) {
                const std::size_t r = std::min<std::size_t>(run, 138);
                runs.push_back({18, static_cast<int>(r - 11)});
                run -= r;
            }
            if (run >= 3) {
                runs.push_back({17, static_cast<int>(run - 3)});
                run = 0;
            }
            while (run--) runs.push_back({0, 0});
        } else {
            runs.push_back({v, 0});
            --run;
            while (run >= 3) {
                const std::size_t r = std::min<std::size_t>(run, 6);
                runs.push_back({16, static_cast<int>(r - 3)});
                run -= r;
            }
            while (run--) runs.push_back({v, 0});
        }
        i = j;
    }
    std::vector<std::uint32_t> cf(19, 0);
    for (const auto& r : runs) cf[static_cast<std::size_t>(r.first)]++;
    std::vector<std::uint8_t> cll;
    huffmanLengths(cf, 7, cll);
    int hclen = 19;
    while (hclen > 4 && cll[kCodeLengthOrder[hclen - 1]] == 0) --hclen;
    std::vector<std::uint32_t> lc, dc, cc;
    canonicalCodes(ll, lc);
    canonicalCodes(dl, dc);
    canonicalCodes(cll, cc);
    bw.put(last ? 1 : 0, 1);
    bw.put(2, 2);
    bw.put(static_cast<std::uint32_t>(hlit - 257), 5);
    bw.put(static_cast<std::uint32_t>(hdist - 1), 5);
    bw.put(static_cast<std::uint32_t>(hclen - 4), 4);
    for (int i = 0; i < hclen; ++i) bw.put(cll[kCodeLengthOrder[i]], 3);
    for (const auto& r : runs) {
        bw.put(cc[static_cast<std::size_t>(r.first)], cll[static_cast<std::size_t>(r.first)]);
        if (r.first == 16) bw.put(static_cast<std::uint32_t>(r.second), 2);
        else if (r.first == 17) bw.put(static_cast<std::uint32_t>(r.second), 3);
        else if (r.first == 18) bw.put(static_cast<std::uint32_t>(r.second), 7);
    }
    for (const Token& t : tokens) {
        if (t.dist == 0) bw.put(lc[t.lit], ll[t.lit]);
        else {
            const int li = lengthCode(t.lit);
            bw.put(lc[static_cast<std::size_t>(257 + li)], ll[static_cast<std::size_t>(257 + li)]);
            if (kLengthExtra[li]) bw.put(static_cast<std::uint32_t>(t.lit - kLengthBase[li]), kLengthExtra[li]);
            const int di = distCode(t.dist);
            bw.put(dc[static_cast<std::size_t>(di)], dl[static_cast<std::size_t>(di)]);
            if (kDistExtra[di]) bw.put(static_cast<std::uint32_t>(t.dist - kDistBase[di]), kDistExtra[di]);
        }
    }
    bw.put(lc[256], ll[256]);
}

std::vector<std::uint8_t> deflateRaw(const std::uint8_t* data, std::size_t size)
{
    std::vector<std::uint8_t> out;
    BitWriter bw(out);
    if (size == 0) {
        bw.put(1, 1);   // un bloc fixe, vide
        bw.put(1, 2);
        bw.put(0, 7);   // le code 256 (fin de bloc) en codage fixe : 7 zéros
        bw.flush();
        return out;
    }
    constexpr int kHashBits = 15;
    constexpr std::size_t kWindow = 32768;
    constexpr int kMaxChain = 48;
    std::vector<std::int32_t> head(std::size_t(1) << kHashBits, -1);
    std::vector<std::int32_t> prev(kWindow, -1);
    auto hash = [&](std::size_t i) {
        return static_cast<std::size_t>(((std::uint32_t(data[i]) << 16) ^ (std::uint32_t(data[i + 1]) << 8) ^ data[i + 2]) * 2654435761u) >>
               (32 - kHashBits);
    };
    auto insert = [&](std::size_t i) {
        if (i + 2 >= size) return;
        const std::size_t h = hash(i) & ((std::size_t(1) << kHashBits) - 1);
        prev[i % kWindow] = head[h];
        head[h] = static_cast<std::int32_t>(i);
    };
    auto longest = [&](std::size_t i, std::size_t& bestDist) -> std::size_t {
        if (i + 2 >= size) return 0;
        const std::size_t h = hash(i) & ((std::size_t(1) << kHashBits) - 1);
        std::int32_t cand = head[h];
        std::size_t best = 0;
        const std::size_t maxLen = std::min<std::size_t>(258, size - i);
        for (int chain = 0; cand >= 0 && chain < kMaxChain; ++chain) {
            const std::size_t c = static_cast<std::size_t>(cand);
            if (i - c > kWindow - 1 || c >= i) break;
            if (data[c + best] == data[i + best] && data[c] == data[i]) {
                std::size_t len = 0;
                while (len < maxLen && data[c + len] == data[i + len]) ++len;
                if (len > best) {
                    best = len;
                    bestDist = i - c;
                    if (len == maxLen) break;
                }
            }
            const std::int32_t p = prev[c % kWindow];
            if (p >= cand) break;   // une entrée périmée de la fenêtre circulaire
            cand = p;
        }
        return best >= 3 ? best : 0;
    };
    std::vector<Token> tokens;
    tokens.reserve(1 << 16);
    std::size_t i = 0;
    while (i < size) {
        std::size_t dist = 0;
        std::size_t len = longest(i, dist);
        if (len >= 3 && len < 64 && i + 1 < size) {
            // Une copie plus longue un octet plus loin ? Alors cet octet seul d'abord (correspondance paresseuse).
            insert(i);
            std::size_t dist2 = 0;
            const std::size_t len2 = longest(i + 1, dist2);
            if (len2 > len) {
                tokens.push_back({data[i], 0});
                ++i;
                len = len2;
                dist = dist2;
            } else {
                tokens.push_back({static_cast<std::uint16_t>(len), static_cast<std::uint16_t>(dist)});
                for (std::size_t k = 1; k < len; ++k) insert(i + k);
                i += len;
                goto flushCheck;
            }
        }
        if (len >= 3) {
            tokens.push_back({static_cast<std::uint16_t>(len), static_cast<std::uint16_t>(dist)});
            for (std::size_t k = 0; k < len; ++k) insert(i + k);
            i += len;
        } else {
            tokens.push_back({data[i], 0});
            insert(i);
            ++i;
        }
    flushCheck:
        if (tokens.size() >= 60000) {
            writeBlock(bw, tokens, false);
            tokens.clear();
        }
    }
    writeBlock(bw, tokens, true);
    bw.flush();
    return out;
}

// ------------------------------------------------------------------------------------------------------------------
// PNG
// ------------------------------------------------------------------------------------------------------------------

const std::uint8_t kPngSignature[8] = {0x89, 'P', 'N', 'G', '\r', '\n', 0x1A, '\n'};

// Le nom d'un bloc PNG, lisible même abîmé : un caractère hors des lettres ASCII devient « ? ».
std::string chunkName(const std::uint8_t* type)
{
    std::string s;
    for (int i = 0; i < 4; ++i) s += (type[i] >= 'A' && type[i] <= 'Z') || (type[i] >= 'a' && type[i] <= 'z') ? static_cast<char>(type[i]) : '?';
    return s;
}

std::uint8_t paeth(int a, int b, int c)
{
    const int p = a + b - c;
    const int pa = std::abs(p - a), pb = std::abs(p - b), pc = std::abs(p - c);
    if (pa <= pb && pa <= pc) return static_cast<std::uint8_t>(a);
    if (pb <= pc) return static_cast<std::uint8_t>(b);
    return static_cast<std::uint8_t>(c);
}

// Défiltre une passe : rows lignes de stride octets, bpp octets par pixel (au moins 1).
void unfilter(std::uint8_t* data, std::size_t rows, std::size_t stride, std::size_t bpp, std::vector<std::uint8_t>& out)
{
    out.assign(rows * stride, 0);
    std::vector<std::uint8_t> zero(stride, 0);
    for (std::size_t y = 0; y < rows; ++y) {
        const std::uint8_t filter = data[y * (stride + 1)];
        const std::uint8_t* in = data + y * (stride + 1) + 1;
        std::uint8_t* cur = out.data() + y * stride;
        const std::uint8_t* up = y ? out.data() + (y - 1) * stride : zero.data();
        switch (filter) {
            case 0: std::memcpy(cur, in, stride); break;
            case 1:
                for (std::size_t i = 0; i < stride; ++i) cur[i] = static_cast<std::uint8_t>(in[i] + (i >= bpp ? cur[i - bpp] : 0));
                break;
            case 2:
                for (std::size_t i = 0; i < stride; ++i) cur[i] = static_cast<std::uint8_t>(in[i] + up[i]);
                break;
            case 3:
                for (std::size_t i = 0; i < stride; ++i) cur[i] = static_cast<std::uint8_t>(in[i] + (((i >= bpp ? cur[i - bpp] : 0) + up[i]) >> 1));
                break;
            case 4:
                for (std::size_t i = 0; i < stride; ++i)
                    cur[i] = static_cast<std::uint8_t>(in[i] + paeth(i >= bpp ? cur[i - bpp] : 0, up[i], i >= bpp ? up[i - bpp] : 0));
                break;
            default: fail("le PNG est abîmé : filtre de ligne inconnu (" + std::to_string(filter) + ")");
        }
    }
}

}  // namespace

std::string badSize(std::int64_t width, std::int64_t height)
{
    if (width == 0 && height == 0) return std::string();
    if (width <= 0 || height <= 0 || width > kMaxSide || height > kMaxSide || width * height > kMaxPixels)
        return "la taille " + std::to_string(width) + " × " + std::to_string(height) +
               " ne convient pas à une image : de 1 à 65 535 pixels de côté, 268 435 456 pixels au plus";
    return std::string();
}

Raster blank(std::int32_t width, std::int32_t height, std::uint32_t argb)
{
    Raster r = sized(width, height);
    const std::uint8_t px[4] = {static_cast<std::uint8_t>(argb >> 16), static_cast<std::uint8_t>(argb >> 8), static_cast<std::uint8_t>(argb),
                                static_cast<std::uint8_t>(argb >> 24)};
    for (std::size_t i = 0; i < r.rgba.size(); i += 4) std::memcpy(&r.rgba[i], px, 4);
    return r;
}

std::uint32_t crc32(const std::uint8_t* data, std::size_t size, std::uint32_t crc)
{
    static const std::array<std::uint32_t, 256> table = [] {
        std::array<std::uint32_t, 256> t{};
        for (std::uint32_t n = 0; n < 256; ++n) {
            std::uint32_t c = n;
            for (int k = 0; k < 8; ++k) c = (c & 1) ? 0xEDB88320u ^ (c >> 1) : c >> 1;
            t[n] = c;
        }
        return t;
    }();
    crc = ~crc;
    for (std::size_t i = 0; i < size; ++i) crc = table[(crc ^ data[i]) & 0xFF] ^ (crc >> 8);
    return ~crc;
}

std::vector<std::uint8_t> zlibCompress(const std::uint8_t* data, std::size_t size)
{
    std::vector<std::uint8_t> out = {0x78, 0x9C};
    const std::vector<std::uint8_t> body = deflateRaw(data, size);
    out.insert(out.end(), body.begin(), body.end());
    putBE32(out, adler32(data, size));
    return out;
}

std::vector<std::uint8_t> zlibDecompress(const std::uint8_t* data, std::size_t size, std::size_t expected)
{
    if (size < 6) fail("données compressées tronquées");
    const int cmf = data[0], flg = data[1];
    if ((cmf & 15) != 8 || ((cmf << 8) | flg) % 31 != 0) fail("en-tête zlib invalide");
    if (flg & 32) fail("dictionnaire zlib prédéfini, non pris en charge");
    std::size_t consumed = 0;
    std::vector<std::uint8_t> out = inflateRaw(data + 2, size - 2, expected, &consumed);
    if (2 + consumed + 4 <= size && readBE32(data + 2 + consumed) != adler32(out.data(), out.size())) fail("somme de contrôle zlib fausse");
    return out;
}

Format sniff(const std::uint8_t* data, std::size_t size)
{
    if (size >= 8 && std::memcmp(data, kPngSignature, 8) == 0) return Format::Png;
    if (size >= 3 && data[0] == 0xFF && data[1] == 0xD8 && data[2] == 0xFF) return Format::Jpeg;
    if (size >= 2 && data[0] == 'B' && data[1] == 'M') return Format::Bmp;
    return Format::Unknown;
}

Format formatOfName(const std::string& path)
{
    const std::size_t dot = path.find_last_of('.');
    const std::size_t sep = path.find_last_of("/\\");
    if (dot == std::string::npos || (sep != std::string::npos && dot < sep)) return Format::Unknown;
    std::string ext = path.substr(dot + 1);
    for (char& c : ext) c = static_cast<char>(c >= 'A' && c <= 'Z' ? c - 'A' + 'a' : c);
    if (ext == "png") return Format::Png;
    if (ext == "bmp" || ext == "dib") return Format::Bmp;
    if (ext == "jpg" || ext == "jpeg" || ext == "jpe" || ext == "jfif") return Format::Jpeg;
    return Format::Unknown;
}

const char* formatName(Format f)
{
    switch (f) {
        case Format::Png: return "PNG";
        case Format::Bmp: return "BMP";
        case Format::Jpeg: return "JPEG";
        default: return "inconnu";
    }
}

Raster decode(const std::uint8_t* data, std::size_t size)
{
    switch (sniff(data, size)) {
        case Format::Png: return decodePng(data, size);
        case Format::Bmp: return decodeBmp(data, size);
        case Format::Jpeg: return decodeJpeg(data, size);
        default: break;
    }
    if (size >= 6 && (std::memcmp(data, "GIF87a", 6) == 0 || std::memcmp(data, "GIF89a", 6) == 0))
        fail("c'est une image GIF, que Filaire ne lit pas encore : PNG, BMP ou JPEG sont attendus");
    if (size >= 4 && (std::memcmp(data, "II*\0", 4) == 0 || std::memcmp(data, "MM\0*", 4) == 0))
        fail("c'est une image TIFF, que Filaire ne lit pas encore : PNG, BMP ou JPEG sont attendus");
    if (size >= 12 && std::memcmp(data, "RIFF", 4) == 0 && std::memcmp(data + 8, "WEBP", 4) == 0)
        fail("c'est une image WebP, que Filaire ne lit pas encore : PNG, BMP ou JPEG sont attendus");
    if (size == 0) fail("le fichier est vide");
    fail("ce n'est pas une image PNG, BMP ou JPEG");
}

Raster decodePng(const std::uint8_t* data, std::size_t size)
{
    const std::string bad = "le PNG est abîmé : ";
    if (size < 8 || std::memcmp(data, kPngSignature, 8) != 0) fail("ce n'est pas un PNG");
    std::size_t pos = 8;
    std::uint32_t width = 0, height = 0;
    int depth = 0, color = -1, interlace = 0;
    std::vector<std::uint8_t> palette;      // RVBA
    std::vector<std::uint8_t> idat;
    bool haveTrns = false;
    std::uint16_t trnsGray = 0, trnsR = 0, trnsG = 0, trnsB = 0;
    bool seenEnd = false;
    while (pos + 8 <= size) {
        const std::uint32_t len = readBE32(data + pos);
        const std::uint8_t* type = data + pos + 4;
        if (len > 0x7FFFFFFFu || pos + 12 + std::size_t(len) > size) fail(bad + "bloc « " + chunkName(type) + " » tronqué");
        const std::uint8_t* body = data + pos + 8;
        const bool critical = (type[0] & 32) == 0;
        if (critical && crc32(type, std::size_t(len) + 4) != readBE32(body + len))
            fail(bad + "somme de contrôle fausse dans le bloc « " + chunkName(type) + " »");
        if (std::memcmp(type, "IHDR", 4) == 0) {
            if (len < 13) fail(bad + "en-tête trop court");
            width = readBE32(body);
            height = readBE32(body + 4);
            depth = body[8];
            color = body[9];
            if (body[10] != 0 || body[11] != 0) fail(bad + "méthode de compression ou de filtre inconnue");
            interlace = body[12];
            if (interlace > 1) fail(bad + "entrelacement inconnu");
            const bool ok = (color == 0 && (depth == 1 || depth == 2 || depth == 4 || depth == 8 || depth == 16)) ||
                            (color == 3 && (depth == 1 || depth == 2 || depth == 4 || depth == 8)) ||
                            ((color == 2 || color == 4 || color == 6) && (depth == 8 || depth == 16));
            if (!ok) fail(bad + "type de couleur " + std::to_string(color) + " en " + std::to_string(depth) + " bits");
            const std::string sz = badSize(width, height);
            if (!sz.empty() || width == 0) fail(sz.empty() ? bad + "image sans pixel" : sz);
        } else if (std::memcmp(type, "PLTE", 4) == 0) {
            if (len % 3 != 0 || len > 768) fail(bad + "palette invalide");
            palette.clear();
            for (std::uint32_t i = 0; i < len; i += 3) {
                palette.push_back(body[i]);
                palette.push_back(body[i + 1]);
                palette.push_back(body[i + 2]);
                palette.push_back(255);
            }
        } else if (std::memcmp(type, "tRNS", 4) == 0) {
            haveTrns = true;
            if (color == 3) {
                for (std::uint32_t i = 0; i < len && i * 4 + 3 < palette.size(); ++i) palette[i * 4 + 3] = body[i];
            } else if (color == 0 && len >= 2) trnsGray = readBE16(body);
            else if (color == 2 && len >= 6) {
                trnsR = readBE16(body);
                trnsG = readBE16(body + 2);
                trnsB = readBE16(body + 4);
            } else haveTrns = false;
        } else if (std::memcmp(type, "IDAT", 4) == 0) {
            idat.insert(idat.end(), body, body + len);
        } else if (std::memcmp(type, "IEND", 4) == 0) {
            seenEnd = true;
            break;
        } else if (critical) {
            fail(bad + "bloc critique inconnu « " + chunkName(type) + " »");
        }
        pos += 12 + std::size_t(len);
    }
    (void)seenEnd;   // un PNG sans IEND se lit quand même, s'il a ses données
    if (color < 0) fail(bad + "pas d'en-tête IHDR");
    if (color == 3 && palette.empty()) fail(bad + "image à palette sans palette");
    if (idat.empty()) fail(bad + "pas de données d'image");
    const int channels = color == 0 ? 1 : color == 2 ? 3 : color == 3 ? 1 : color == 4 ? 2 : 4;
    const std::size_t bitsPerPixel = static_cast<std::size_t>(channels * depth);
    const std::size_t bpp = std::max<std::size_t>(1, bitsPerPixel / 8);
    // Les passes : une seule, ou les sept d'Adam7.
    struct Pass {
        int x0, y0, dx, dy;
    };
    const Pass adam7[7] = {{0, 0, 8, 8}, {4, 0, 8, 8}, {0, 4, 4, 8}, {2, 0, 4, 4}, {0, 2, 2, 4}, {1, 0, 2, 2}, {0, 1, 1, 2}};
    const Pass whole[1] = {{0, 0, 1, 1}};
    const Pass* passes = interlace ? adam7 : whole;
    const int npass = interlace ? 7 : 1;
    std::size_t expected = 0;
    for (int p = 0; p < npass; ++p) {
        const std::size_t pw = (width - static_cast<std::uint32_t>(passes[p].x0) + static_cast<std::uint32_t>(passes[p].dx) - 1) / static_cast<std::uint32_t>(passes[p].dx);
        const std::size_t ph = (height - static_cast<std::uint32_t>(passes[p].y0) + static_cast<std::uint32_t>(passes[p].dy) - 1) / static_cast<std::uint32_t>(passes[p].dy);
        if (pw && ph) expected += ph * (1 + (pw * bitsPerPixel + 7) / 8);
    }
    std::vector<std::uint8_t> raw;
    try {
        raw = zlibDecompress(idat.data(), idat.size(), expected + 65536);   // des octets en trop sont ignorés
    } catch (const Failure& e) {
        fail(bad + e.what());
    }
    if (raw.size() < expected) fail(bad + "données tronquées (" + std::to_string(raw.size()) + " octets sur " + std::to_string(expected) + ")");
    Raster r = sized(static_cast<std::int32_t>(width), static_cast<std::int32_t>(height));
    std::size_t offset = 0;
    std::vector<std::uint8_t> rows;
    for (int p = 0; p < npass; ++p) {
        const std::size_t pw = (width - static_cast<std::uint32_t>(passes[p].x0) + static_cast<std::uint32_t>(passes[p].dx) - 1) / static_cast<std::uint32_t>(passes[p].dx);
        const std::size_t ph = (height - static_cast<std::uint32_t>(passes[p].y0) + static_cast<std::uint32_t>(passes[p].dy) - 1) / static_cast<std::uint32_t>(passes[p].dy);
        if (!pw || !ph) continue;
        const std::size_t stride = (pw * bitsPerPixel + 7) / 8;
        unfilter(raw.data() + offset, ph, stride, bpp, rows);
        offset += ph * (stride + 1);
        for (std::size_t y = 0; y < ph; ++y) {
            const std::uint8_t* row = rows.data() + y * stride;
            const std::size_t oy = static_cast<std::size_t>(passes[p].y0) + y * static_cast<std::size_t>(passes[p].dy);
            for (std::size_t x = 0; x < pw; ++x) {
                const std::size_t ox = static_cast<std::size_t>(passes[p].x0) + x * static_cast<std::size_t>(passes[p].dx);
                std::uint8_t* px = &r.rgba[(oy * width + ox) * 4];
                auto sample = [&](int c) -> std::uint32_t {   // la composante c du pixel x, à sa profondeur
                    if (depth == 8) return row[x * static_cast<std::size_t>(channels) + static_cast<std::size_t>(c)];
                    if (depth == 16) return readBE16(row + (x * static_cast<std::size_t>(channels) + static_cast<std::size_t>(c)) * 2);
                    const std::size_t bit = x * static_cast<std::size_t>(depth);
                    return (row[bit / 8] >> (8 - depth - static_cast<int>(bit % 8))) & ((1u << depth) - 1);
                };
                auto to8 = [&](std::uint32_t v) -> std::uint8_t {
                    if (depth == 16) return static_cast<std::uint8_t>(v >> 8);
                    if (depth == 8) return static_cast<std::uint8_t>(v);
                    return static_cast<std::uint8_t>(v * 255 / ((1u << depth) - 1));
                };
                switch (color) {
                    case 0: {
                        const std::uint32_t g = sample(0);
                        px[0] = px[1] = px[2] = to8(g);
                        px[3] = haveTrns && g == trnsGray ? 0 : 255;
                        break;
                    }
                    case 2: {
                        const std::uint32_t rr = sample(0), gg = sample(1), bb = sample(2);
                        px[0] = to8(rr);
                        px[1] = to8(gg);
                        px[2] = to8(bb);
                        px[3] = haveTrns && rr == trnsR && gg == trnsG && bb == trnsB ? 0 : 255;
                        break;
                    }
                    case 3: {
                        const std::uint32_t i = sample(0);
                        if (i * 4 + 3 < palette.size()) std::memcpy(px, &palette[i * 4], 4);
                        else {   // hors de la palette : noir, comme libpng
                            px[0] = px[1] = px[2] = 0;
                            px[3] = 255;
                        }
                        break;
                    }
                    case 4:
                        px[0] = px[1] = px[2] = to8(sample(0));
                        px[3] = to8(sample(1));
                        break;
                    default:
                        for (int c = 0; c < 4; ++c) px[c] = to8(sample(c));
                        break;
                }
            }
        }
    }
    return r;
}

std::vector<std::uint8_t> encodePng(const Raster& r)
{
    if (r.width <= 0 || r.height <= 0) fail("une image vide ne s'écrit pas");
    const bool hasAlpha = !opaque(r);
    const bool isGray = gray(r);
    const int channels = isGray ? (hasAlpha ? 2 : 1) : (hasAlpha ? 4 : 3);
    const int color = isGray ? (hasAlpha ? 4 : 0) : (hasAlpha ? 6 : 2);
    const std::size_t w = static_cast<std::size_t>(r.width), h = static_cast<std::size_t>(r.height);
    const std::size_t stride = w * static_cast<std::size_t>(channels);
    std::vector<std::uint8_t> raw(h * (stride + 1));
    std::vector<std::uint8_t> line(stride), prevLine(stride, 0), candidate(stride);
    const std::size_t bpp = static_cast<std::size_t>(channels);
    for (std::size_t y = 0; y < h; ++y) {
        const std::uint8_t* src = &r.rgba[y * w * 4];
        for (std::size_t x = 0; x < w; ++x) {
            const std::uint8_t* p = src + x * 4;
            std::uint8_t* d = &line[x * bpp];
            if (isGray) {
                d[0] = p[0];
                if (hasAlpha) d[1] = p[3];
            } else {
                d[0] = p[0];
                d[1] = p[1];
                d[2] = p[2];
                if (hasAlpha) d[3] = p[3];
            }
        }
        // Le filtre qui donne la plus petite somme des écarts (signés) : la règle de libpng.
        std::uint64_t bestCost = ~std::uint64_t(0);
        int best = 0;
        for (int f = 0; f < 5; ++f) {
            std::uint64_t cost = 0;
            for (std::size_t i = 0; i < stride; ++i) {
                const int a = i >= bpp ? line[i - bpp] : 0, b = prevLine[i], c = i >= bpp ? prevLine[i - bpp] : 0;
                int pred = 0;
                if (f == 1) pred = a;
                else if (f == 2) pred = b;
                else if (f == 3) pred = (a + b) >> 1;
                else if (f == 4) pred = paeth(a, b, c);
                const std::uint8_t v = static_cast<std::uint8_t>(line[i] - pred);
                candidate[i] = v;
                cost += static_cast<std::uint64_t>(v < 128 ? v : 256 - v);
            }
            if (cost < bestCost) {
                bestCost = cost;
                best = f;
                std::memcpy(&raw[y * (stride + 1) + 1], candidate.data(), stride);
            }
        }
        raw[y * (stride + 1)] = static_cast<std::uint8_t>(best);
        std::swap(line, prevLine);
    }
    std::vector<std::uint8_t> out(kPngSignature, kPngSignature + 8);
    auto chunk = [&out](const char* type, const std::vector<std::uint8_t>& body) {
        putBE32(out, static_cast<std::uint32_t>(body.size()));
        const std::size_t start = out.size();
        out.insert(out.end(), type, type + 4);
        out.insert(out.end(), body.begin(), body.end());
        putBE32(out, crc32(&out[start], body.size() + 4));
    };
    std::vector<std::uint8_t> ihdr;
    putBE32(ihdr, static_cast<std::uint32_t>(r.width));
    putBE32(ihdr, static_cast<std::uint32_t>(r.height));
    ihdr.push_back(8);
    ihdr.push_back(static_cast<std::uint8_t>(color));
    ihdr.push_back(0);
    ihdr.push_back(0);
    ihdr.push_back(0);
    chunk("IHDR", ihdr);
    chunk("IDAT", zlibCompress(raw.data(), raw.size()));
    chunk("IEND", {});
    return out;
}

// ------------------------------------------------------------------------------------------------------------------
// BMP
// ------------------------------------------------------------------------------------------------------------------

namespace {

// Les bits d'un masque : leur décalage et leur nombre.
void maskShift(std::uint32_t mask, int& shift, int& bits)
{
    shift = 0;
    bits = 0;
    if (!mask) return;
    while (!((mask >> shift) & 1)) ++shift;
    while (shift + bits < 32 && ((mask >> (shift + bits)) & 1)) ++bits;
}

std::uint8_t scaleBits(std::uint32_t v, int bits)
{
    if (bits <= 0) return 255;
    if (bits >= 8) return static_cast<std::uint8_t>(v >> (bits - 8));
    return static_cast<std::uint8_t>((v * 255 + ((1u << bits) - 1) / 2) / ((1u << bits) - 1));
}

}  // namespace

Raster decodeBmp(const std::uint8_t* data, std::size_t size)
{
    const std::string bad = "le BMP est abîmé : ";
    if (size < 26 || data[0] != 'B' || data[1] != 'M') fail("ce n'est pas un BMP");
    const std::uint32_t offBits = readLE32(data + 10);
    const std::uint32_t headerSize = readLE32(data + 14);
    std::int64_t width = 0, height = 0;
    int bpp = 0;
    std::uint32_t compression = 0, colorsUsed = 0;
    std::uint32_t masks[4] = {0, 0, 0, 0};
    std::size_t paletteEntry = 4;
    if (headerSize == 12) {
        width = readLE16(data + 18);
        height = readLE16(data + 20);
        bpp = readLE16(data + 24);
        paletteEntry = 3;
    } else if (headerSize >= 40 && 14 + std::size_t(headerSize) <= size) {
        width = static_cast<std::int32_t>(readLE32(data + 18));
        height = static_cast<std::int32_t>(readLE32(data + 22));
        bpp = readLE16(data + 28);
        compression = readLE32(data + 30);
        colorsUsed = readLE32(data + 46);
        if (headerSize >= 52) {
            masks[0] = readLE32(data + 54);
            masks[1] = readLE32(data + 58);
            masks[2] = readLE32(data + 62);
        }
        if (headerSize >= 56) masks[3] = readLE32(data + 66);
    } else fail(bad + "en-tête de " + std::to_string(headerSize) + " octets");
    const bool topDown = height < 0;
    if (topDown) height = -height;
    const std::string sz = badSize(width, height);
    if (!sz.empty() || width == 0) fail(sz.empty() ? bad + "image sans pixel" : sz);
    if (compression == 4 || compression == 5) fail("ce BMP contient un " + std::string(compression == 4 ? "JPEG" : "PNG") + ", que Filaire n'y lit pas");
    if (compression == 3 || compression == 6) {   // BI_BITFIELDS, BI_ALPHABITFIELDS : masques après l'en-tête de 40 octets
        if (headerSize == 40) {
            const std::size_t n = compression == 6 ? 4 : 3;
            if (14 + 40 + 4 * n > size) fail(bad + "masques absents");
            for (std::size_t i = 0; i < n; ++i) masks[i] = readLE32(data + 54 + 4 * i);
        }
    } else if (compression == 0) {
        if (bpp == 16) {
            masks[0] = 0x7C00;
            masks[1] = 0x03E0;
            masks[2] = 0x001F;
            masks[3] = 0;
        } else if (bpp == 32) {
            // 32 bits sans masque : l'octet restant est lu comme une transparence (des programmes l'y mettent), sauf
            // s'il vaut 0 partout (voir la fin).
            masks[0] = 0x00FF0000;
            masks[1] = 0x0000FF00;
            masks[2] = 0x000000FF;
            masks[3] = 0xFF000000;
        }
    } else if (!((compression == 1 && bpp == 8) || (compression == 2 && bpp == 4))) {
        fail(bad + "compression " + std::to_string(compression) + " avec " + std::to_string(bpp) + " bits par pixel");
    }
    if (bpp != 1 && bpp != 2 && bpp != 4 && bpp != 8 && bpp != 16 && bpp != 24 && bpp != 32) fail(bad + std::to_string(bpp) + " bits par pixel");
    std::vector<std::uint8_t> palette;   // RVBA
    if (bpp <= 8) {
        std::size_t n = colorsUsed ? colorsUsed : (std::size_t(1) << bpp);
        if (n > 256) n = 256;
        const std::size_t start = 14 + headerSize + ((compression == 3 && headerSize == 40) ? 12 : 0);
        for (std::size_t i = 0; i < n && start + (i + 1) * paletteEntry <= size; ++i) {
            const std::uint8_t* e = data + start + i * paletteEntry;
            palette.push_back(e[2]);
            palette.push_back(e[1]);
            palette.push_back(e[0]);
            palette.push_back(255);
        }
        if (palette.empty()) fail(bad + "palette absente");
    }
    if (offBits >= size) fail(bad + "pas de pixels");
    const std::size_t w = static_cast<std::size_t>(width), h = static_cast<std::size_t>(height);
    Raster r = sized(static_cast<std::int32_t>(width), static_cast<std::int32_t>(height));
    auto row = [&](std::size_t y) { return &r.rgba[(topDown ? y : h - 1 - y) * w * 4]; };   // y : la y-ième ligne du fichier
    auto paletteColor = [&](std::size_t i, std::uint8_t* px) {
        if (i * 4 + 3 < palette.size()) std::memcpy(px, &palette[i * 4], 4);
        else {
            px[0] = px[1] = px[2] = 0;
            px[3] = 255;
        }
    };
    const std::uint8_t* pixels = data + offBits;
    const std::size_t avail = size - offBits;
    if (compression == 1 || compression == 2) {
        // RLE8, RLE4 : ce que le fichier ne peint pas reste transparent… comme le disent les documentations, noir et
        // opaque pour Windows : on suit Windows.
        for (std::size_t i = 3; i < r.rgba.size(); i += 4) r.rgba[i] = 255;
        std::size_t x = 0, y = 0, i = 0;
        const bool rle4 = compression == 2;
        while (i + 1 < avail && y < h) {
            const std::uint8_t n = pixels[i], c = pixels[i + 1];
            i += 2;
            if (n > 0) {
                for (std::size_t k = 0; k < n && x < w; ++k, ++x)
                    paletteColor(rle4 ? ((k & 1) ? (c & 15) : (c >> 4)) : c, row(y) + x * 4);
            } else if (c == 0) {
                x = 0;
                ++y;
            } else if (c == 1) {
                break;
            } else if (c == 2) {
                if (i + 1 >= avail) break;
                x += pixels[i];
                y += pixels[i + 1];
                i += 2;
            } else {
                const std::size_t count = c;
                const std::size_t bytes = rle4 ? (count + 1) / 2 : count;
                for (std::size_t k = 0; k < count && i + (rle4 ? k / 2 : k) < avail; ++k) {
                    const std::uint8_t b = pixels[i + (rle4 ? k / 2 : k)];
                    if (x < w && y < h) paletteColor(rle4 ? ((k & 1) ? (b & 15) : (b >> 4)) : b, row(y) + x * 4);
                    ++x;
                }
                i += (bytes + 1) & ~std::size_t(1);
            }
        }
        return r;
    }
    const std::size_t stride = ((w * static_cast<std::size_t>(bpp) + 31) / 32) * 4;
    if (stride * h > avail + stride) fail(bad + "pixels tronqués");
    int shift[4], bits[4];
    for (int c = 0; c < 4; ++c) maskShift(masks[c], shift[c], bits[c]);
    for (std::size_t y = 0; y < h; ++y) {
        const std::size_t begin = y * stride;
        std::uint8_t* out = row(y);
        for (std::size_t x = 0; x < w; ++x) {
            std::uint8_t* px = out + x * 4;
            if (bpp <= 8) {
                const std::size_t bit = x * static_cast<std::size_t>(bpp);
                const std::size_t at = begin + bit / 8;
                const std::uint8_t b = at < avail ? pixels[at] : 0;
                paletteColor((b >> (8 - bpp - static_cast<int>(bit % 8))) & ((1 << bpp) - 1), px);
            } else if (bpp == 24) {
                const std::size_t at = begin + x * 3;
                if (at + 2 < avail) {
                    px[0] = pixels[at + 2];
                    px[1] = pixels[at + 1];
                    px[2] = pixels[at];
                }
                px[3] = 255;
            } else {
                const std::size_t at = begin + x * static_cast<std::size_t>(bpp / 8);
                std::uint32_t v = 0;
                if (bpp == 16 && at + 1 < avail) v = readLE16(pixels + at);
                else if (bpp == 32 && at + 3 < avail) v = readLE32(pixels + at);
                for (int c = 0; c < 3; ++c) px[c] = scaleBits((v & masks[c]) >> shift[c], bits[c]);
                px[3] = masks[3] ? scaleBits((v & masks[3]) >> shift[3], bits[3]) : 255;
            }
        }
    }
    // En 32 bits sans masque, une transparence nulle partout est un octet inutilisé, pas une image invisible : opaque.
    if (compression == 0 && bpp == 32) {
        bool allZero = true;
        for (std::size_t i = 3; i < r.rgba.size() && allZero; i += 4) allZero = r.rgba[i] == 0;
        if (allZero)
            for (std::size_t i = 3; i < r.rgba.size(); i += 4) r.rgba[i] = 255;
    }
    return r;
}

std::vector<std::uint8_t> encodeBmp(const Raster& r)
{
    if (r.width <= 0 || r.height <= 0) fail("une image vide ne s'écrit pas");
    const bool alpha = !opaque(r);
    const std::size_t w = static_cast<std::size_t>(r.width), h = static_cast<std::size_t>(r.height);
    const int bpp = alpha ? 32 : 24;
    const std::size_t stride = ((w * static_cast<std::size_t>(bpp) + 31) / 32) * 4;
    const std::uint32_t header = alpha ? 108 : 40;   // BITMAPV4HEADER, pour dire le masque de la transparence
    const std::uint32_t offBits = 14 + header;
    std::vector<std::uint8_t> out;
    out.reserve(offBits + stride * h);
    out.push_back('B');
    out.push_back('M');
    putLE32(out, static_cast<std::uint32_t>(offBits + stride * h));
    putLE32(out, 0);
    putLE32(out, offBits);
    putLE32(out, header);
    putLE32(out, static_cast<std::uint32_t>(r.width));
    putLE32(out, static_cast<std::uint32_t>(r.height));   // de bas en haut, comme d'ordinaire
    putLE16(out, 1);
    putLE16(out, static_cast<std::uint32_t>(bpp));
    putLE32(out, alpha ? 3 : 0);   // BI_BITFIELDS : les masques suivent, dans l'en-tête V4
    putLE32(out, static_cast<std::uint32_t>(stride * h));
    putLE32(out, 2835);   // 72 points par pouce
    putLE32(out, 2835);
    putLE32(out, 0);
    putLE32(out, 0);
    if (alpha) {
        putLE32(out, 0x00FF0000);
        putLE32(out, 0x0000FF00);
        putLE32(out, 0x000000FF);
        putLE32(out, 0xFF000000);
        putLE32(out, 0x73524742);   // LCS_sRGB
        for (int i = 0; i < 12; ++i) putLE32(out, 0);   // les extrémités et les gammas, inutiles en sRGB
    }
    std::vector<std::uint8_t> line(stride, 0);
    for (std::size_t y = 0; y < h; ++y) {
        const std::uint8_t* src = &r.rgba[(h - 1 - y) * w * 4];
        for (std::size_t x = 0; x < w; ++x) {
            const std::uint8_t* p = src + x * 4;
            if (alpha) {
                line[x * 4] = p[2];
                line[x * 4 + 1] = p[1];
                line[x * 4 + 2] = p[0];
                line[x * 4 + 3] = p[3];
            } else {
                line[x * 3] = p[2];
                line[x * 3 + 1] = p[1];
                line[x * 3 + 2] = p[0];
            }
        }
        out.insert(out.end(), line.begin(), line.end());
    }
    return out;
}

// ------------------------------------------------------------------------------------------------------------------
// JPEG : lecture (classique et progressif, codage de Huffman)
// ------------------------------------------------------------------------------------------------------------------

namespace {

const std::uint8_t kZigzag[64] = {0,  1,  8,  16, 9,  2,  3,  10, 17, 24, 32, 25, 18, 11, 4,  5,  12, 19, 26, 33, 40, 48,
                                  41, 34, 27, 20, 13, 6,  7,  14, 21, 28, 35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23,
                                  30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63};

// Les tables de Huffman standard (annexe K.3) : celles qu'écrit l'encodeur, et celles que suppose un JPEG qui n'en
// définit pas, comme le MJPEG d'une caméra ou d'un AVI (0.51) ; libjpeg fait de même.
const std::uint8_t kDcLumCounts[16] = {0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0};
const std::uint8_t kDcLumValues[12] = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11};
const std::uint8_t kDcChromCounts[16] = {0, 3, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0};
const std::uint8_t kDcChromValues[12] = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11};
const std::uint8_t kAcLumCounts[16] = {0, 2, 1, 3, 3, 2, 4, 3, 5, 5, 4, 4, 0, 0, 1, 0x7d};
const std::uint8_t kAcLumValues[162] = {
    0x01, 0x02, 0x03, 0x00, 0x04, 0x11, 0x05, 0x12, 0x21, 0x31, 0x41, 0x06, 0x13, 0x51, 0x61, 0x07, 0x22, 0x71, 0x14, 0x32, 0x81,
    0x91, 0xa1, 0x08, 0x23, 0x42, 0xb1, 0xc1, 0x15, 0x52, 0xd1, 0xf0, 0x24, 0x33, 0x62, 0x72, 0x82, 0x09, 0x0a, 0x16, 0x17, 0x18,
    0x19, 0x1a, 0x25, 0x26, 0x27, 0x28, 0x29, 0x2a, 0x34, 0x35, 0x36, 0x37, 0x38, 0x39, 0x3a, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48,
    0x49, 0x4a, 0x53, 0x54, 0x55, 0x56, 0x57, 0x58, 0x59, 0x5a, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6a, 0x73, 0x74, 0x75,
    0x76, 0x77, 0x78, 0x79, 0x7a, 0x83, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89, 0x8a, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97, 0x98, 0x99,
    0x9a, 0xa2, 0xa3, 0xa4, 0xa5, 0xa6, 0xa7, 0xa8, 0xa9, 0xaa, 0xb2, 0xb3, 0xb4, 0xb5, 0xb6, 0xb7, 0xb8, 0xb9, 0xba, 0xc2, 0xc3,
    0xc4, 0xc5, 0xc6, 0xc7, 0xc8, 0xc9, 0xca, 0xd2, 0xd3, 0xd4, 0xd5, 0xd6, 0xd7, 0xd8, 0xd9, 0xda, 0xe1, 0xe2, 0xe3, 0xe4, 0xe5,
    0xe6, 0xe7, 0xe8, 0xe9, 0xea, 0xf1, 0xf2, 0xf3, 0xf4, 0xf5, 0xf6, 0xf7, 0xf8, 0xf9, 0xfa};
const std::uint8_t kAcChromCounts[16] = {0, 2, 1, 2, 4, 4, 3, 4, 7, 5, 4, 4, 0, 1, 2, 0x77};
const std::uint8_t kAcChromValues[162] = {
    0x00, 0x01, 0x02, 0x03, 0x11, 0x04, 0x05, 0x21, 0x31, 0x06, 0x12, 0x41, 0x51, 0x07, 0x61, 0x71, 0x13, 0x22, 0x32, 0x81, 0x08,
    0x14, 0x42, 0x91, 0xa1, 0xb1, 0xc1, 0x09, 0x23, 0x33, 0x52, 0xf0, 0x15, 0x62, 0x72, 0xd1, 0x0a, 0x16, 0x24, 0x34, 0xe1, 0x25,
    0xf1, 0x17, 0x18, 0x19, 0x1a, 0x26, 0x27, 0x28, 0x29, 0x2a, 0x35, 0x36, 0x37, 0x38, 0x39, 0x3a, 0x43, 0x44, 0x45, 0x46, 0x47,
    0x48, 0x49, 0x4a, 0x53, 0x54, 0x55, 0x56, 0x57, 0x58, 0x59, 0x5a, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6a, 0x73, 0x74,
    0x75, 0x76, 0x77, 0x78, 0x79, 0x7a, 0x82, 0x83, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89, 0x8a, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97,
    0x98, 0x99, 0x9a, 0xa2, 0xa3, 0xa4, 0xa5, 0xa6, 0xa7, 0xa8, 0xa9, 0xaa, 0xb2, 0xb3, 0xb4, 0xb5, 0xb6, 0xb7, 0xb8, 0xb9, 0xba,
    0xc2, 0xc3, 0xc4, 0xc5, 0xc6, 0xc7, 0xc8, 0xc9, 0xca, 0xd2, 0xd3, 0xd4, 0xd5, 0xd6, 0xd7, 0xd8, 0xd9, 0xda, 0xe2, 0xe3, 0xe4,
    0xe5, 0xe6, 0xe7, 0xe8, 0xe9, 0xea, 0xf2, 0xf3, 0xf4, 0xf5, 0xf6, 0xf7, 0xf8, 0xf9, 0xfa};

struct JpegHuffman {
    bool present = false;
    std::uint8_t lookupLen[512];    // les codes de 9 bits au plus : longueur (0 : plus long)
    std::uint8_t lookupSym[512];
    std::int32_t maxcode[18];       // le plus grand code de chaque longueur (−1 sans code), décalé à 16 bits ensuite
    std::int32_t valptr[17];
    std::int32_t mincode[17];
    std::uint8_t values[256];
    // Faux si les longueurs ne forment pas un code (plus de codes d'une longueur qu'il n'y a de place).
    bool build(const std::uint8_t counts[16], const std::uint8_t* vals, int total)
    {
        present = true;
        std::memcpy(values, vals, static_cast<std::size_t>(total));
        std::memset(lookupLen, 0, sizeof lookupLen);
        int code = 0, k = 0;
        for (int len = 1; len <= 16; ++len) {
            valptr[len] = k;
            mincode[len] = code;
            for (int i = 0; i < counts[len - 1]; ++i) {
                if (code >= (1 << len)) return false;
                if (len <= 9) {
                    const int fill = 1 << (9 - len);
                    for (int f = 0; f < fill; ++f) {
                        lookupLen[(code << (9 - len)) + f] = static_cast<std::uint8_t>(len);
                        lookupSym[(code << (9 - len)) + f] = values[k];
                    }
                }
                ++code;
                ++k;
            }
            maxcode[len] = counts[len - 1] ? code - 1 : -1;
            code <<= 1;
        }
        maxcode[17] = 0x7FFFFFFF;
        return true;
    }
};

struct Component {
    int id = 0, h = 1, v = 1, tq = 0;
    int blocksW = 0, blocksH = 0;    // les blocs qui couvrent la composante
    int paddedW = 0, paddedH = 0;    // les blocs rangés, MCU complètes comprises
    int width = 0, height = 0;       // la composante, en pixels (sous-échantillonnée)
    std::vector<std::int16_t> coef;  // 64 coefficients par bloc, dans l'ordre naturel
    int dcPred = 0;
    int td = 0, ta = 0;
    std::vector<std::uint8_t> plane;
};

struct JpegReader {
    const std::uint8_t* data;
    std::size_t size;
    std::size_t pos = 0;
    // L'entropie
    std::uint32_t bitBuffer = 0;
    int bitCount = 0;
    bool hitMarker = false;
    int marker = 0;
    std::string bad = "le JPEG est abîmé : ";

    std::uint16_t qt[4][64] = {};
    bool qtPresent[4] = {};
    JpegHuffman dc[4], ac[4];
    std::vector<Component> comps;
    int width = 0, height = 0;
    int hmax = 1, vmax = 1;
    int mcusX = 0, mcusY = 0;
    bool progressive = false;
    int restartInterval = 0;
    int adobeTransform = -1;   // −1 : pas de marqueur Adobe
    bool jfif = false;
    int orientation = 1;
    int eobrun = 0;
    bool seenFrame = false;

    JpegReader(const std::uint8_t* d, std::size_t s) : data(d), size(s) {}

    std::uint8_t byte()
    {
        if (pos >= size) fail(bad + "fichier tronqué");
        return data[pos++];
    }
    std::uint16_t word()
    {
        const int hi = byte();
        return static_cast<std::uint16_t>((hi << 8) | byte());
    }

    // L'entropie : les octets FF 00 valent FF ; un marqueur arrête la lecture (des zéros ensuite).
    void fill()
    {
        while (bitCount <= 24) {
            std::uint32_t b = 0;
            if (!hitMarker && pos < size) {
                b = data[pos];
                if (b == 0xFF) {
                    std::size_t q = pos + 1;
                    while (q < size && data[q] == 0xFF) ++q;   // des FF de remplissage
                    if (q < size && data[q] == 0x00) pos = q + 1;
                    else {
                        hitMarker = true;
                        marker = q < size ? data[q] : 0xD9;
                        b = 0;
                    }
                } else ++pos;
            } else {
                hitMarker = true;
            }
            bitBuffer |= b << (24 - bitCount);
            bitCount += 8;
        }
    }
    int bit()
    {
        if (bitCount < 1) fill();
        const int v = static_cast<int>(bitBuffer >> 31);
        bitBuffer <<= 1;
        --bitCount;
        return v;
    }
    int bits(int n)
    {
        if (n == 0) return 0;
        if (bitCount < n) fill();
        const int v = static_cast<int>(bitBuffer >> (32 - n));
        bitBuffer <<= n;
        bitCount -= n;
        return v;
    }
    static int extend(int v, int n) { return v < (1 << (n - 1)) ? v - (1 << n) + 1 : v; }
    int receiveExtend(int n) { return n ? extend(bits(n), n) : 0; }
    int decode(const JpegHuffman& t)
    {
        if (!t.present) fail(bad + "table de Huffman absente");
        if (bitCount < 16) fill();
        const int peek = static_cast<int>(bitBuffer >> 23);
        const int len = t.lookupLen[peek];
        if (len) {
            bitBuffer <<= len;
            bitCount -= len;
            return t.lookupSym[peek];
        }
        // Plus de 9 bits.
        int code = static_cast<int>(bitBuffer >> 22) ;   // 10 bits
        int l = 10;
        while (l <= 16 && code > t.maxcode[l]) {
            code = static_cast<int>(bitBuffer >> (31 - l));
            ++l;
        }
        if (l > 16) fail(bad + "code de Huffman invalide");
        bitBuffer <<= l;
        bitCount -= l;
        const int idx = t.valptr[l] + code - t.mincode[l];
        if (idx < 0 || idx > 255) fail(bad + "code de Huffman invalide");
        return t.values[idx];
    }

    void resetEntropy()
    {
        bitBuffer = 0;
        bitCount = 0;
        hitMarker = false;
        eobrun = 0;
        for (Component& c : comps) c.dcPred = 0;
    }

    // Après un intervalle : le marqueur RSTn attendu. Les bits restants sont perdus ; on avance jusqu'au marqueur
    // suivant (les octets FF 00 sont des données), et on passe le marqueur si c'est bien un RSTn.
    void restart()
    {
        bitBuffer = 0;
        bitCount = 0;
        if (!hitMarker) {
            marker = 0;
            while (pos < size) {
                if (data[pos] != 0xFF) {
                    ++pos;
                    continue;
                }
                std::size_t q = pos + 1;
                while (q < size && data[q] == 0xFF) ++q;
                if (q >= size) break;
                if (data[q] != 0x00) {
                    marker = data[q];
                    break;
                }
                pos = q + 1;
            }
        }
        if (marker >= 0xD0 && marker <= 0xD7) {
            while (pos < size && data[pos] == 0xFF) ++pos;
            if (pos < size) ++pos;   // le code RSTn
        }
        hitMarker = false;
        marker = 0;
        eobrun = 0;
        for (Component& c : comps) c.dcPred = 0;
    }

    void readDqt(std::size_t end)
    {
        while (pos < end) {
            const int pq = byte();
            const int precision = pq >> 4, id = pq & 15;
            if (id > 3) fail(bad + "table de quantification " + std::to_string(id));
            for (int i = 0; i < 64; ++i) qt[id][kZigzag[i]] = precision ? word() : byte();
            qtPresent[id] = true;
        }
    }
    void readDht(std::size_t end)
    {
        while (pos < end) {
            const int tc = byte();
            const int cls = tc >> 4, id = tc & 15;
            if (cls > 1 || id > 3) fail(bad + "table de Huffman " + std::to_string(tc));
            std::uint8_t counts[16];
            int total = 0;
            for (int i = 0; i < 16; ++i) {
                counts[i] = byte();
                total += counts[i];
            }
            if (total > 256) fail(bad + "table de Huffman trop grande");
            std::uint8_t vals[256];
            for (int i = 0; i < total; ++i) vals[i] = byte();
            if (!(cls ? ac[id] : dc[id]).build(counts, vals, total)) fail(bad + "table de Huffman invalide");
        }
    }
    void readSof(int type)
    {
        if (seenFrame) fail(bad + "plusieurs images dans le fichier");
        seenFrame = true;
        progressive = type == 0xC2;
        const int precision = byte();
        if (precision != 8) fail("ce JPEG a " + std::to_string(precision) + " bits par composante : Filaire n'en lit que 8");
        height = word();
        width = word();
        const int n = byte();
        if (height == 0) fail("ce JPEG ne dit pas sa hauteur (marqueur DNL), que Filaire ne lit pas");
        const std::string sz = badSize(width, height);
        if (!sz.empty() || width == 0) fail(sz.empty() ? bad + "image sans pixel" : sz);
        if (n != 1 && n != 3 && n != 4) fail(bad + std::to_string(n) + " composantes");
        comps.assign(static_cast<std::size_t>(n), Component());
        for (Component& c : comps) {
            c.id = byte();
            const int hv = byte();
            c.h = hv >> 4;
            c.v = hv & 15;
            c.tq = byte();
            if (c.h < 1 || c.h > 4 || c.v < 1 || c.v > 4 || c.tq > 3) fail(bad + "échantillonnage invalide");
            hmax = (std::max)(hmax, c.h);
            vmax = (std::max)(vmax, c.v);
        }
        mcusX = (width + 8 * hmax - 1) / (8 * hmax);
        mcusY = (height + 8 * vmax - 1) / (8 * vmax);
        std::uint64_t most = 0;
        for (Component& c : comps) {
            c.width = (width * c.h + hmax - 1) / hmax;
            c.height = (height * c.v + vmax - 1) / vmax;
            c.blocksW = (c.width + 7) / 8;
            c.blocksH = (c.height + 7) / 8;
            c.paddedW = mcusX * c.h;
            c.paddedH = mcusY * c.v;
            most = (std::max)(most, static_cast<std::uint64_t>(c.blocksW) * static_cast<std::uint64_t>(c.blocksH));
        }
        // Chaque bloc de 8 × 8 coûte au moins un bit, dès le premier parcours qui le code : des données trop courtes pour
        // la composante la plus grande trahissent un en-tête abîmé, qui se décoderait sinon longuement, en zéros (0.51).
        if (static_cast<std::uint64_t>(size) * 8 < most)
            fail(bad + "trop peu de données pour une image de " + std::to_string(width) + " × " + std::to_string(height));
        for (Component& c : comps)
            c.coef.assign(static_cast<std::size_t>(c.paddedW) * static_cast<std::size_t>(c.paddedH) * 64, 0);
    }
    void readApp(int n, std::size_t end)
    {
        const std::size_t len = end - pos;
        if (n == 0 && len >= 5 && std::memcmp(data + pos, "JFIF\0", 5) == 0) jfif = true;
        if (n == 14 && len >= 12 && std::memcmp(data + pos, "Adobe", 5) == 0) adobeTransform = data[pos + 11];
        if (n == 1 && len >= 14 && std::memcmp(data + pos, "Exif\0\0", 6) == 0) readExif(data + pos + 6, len - 6);
    }
    void readExif(const std::uint8_t* t, std::size_t len)
    {
        if (len < 8) return;
        const bool le = t[0] == 'I' && t[1] == 'I';
        if (!le && !(t[0] == 'M' && t[1] == 'M')) return;
        auto u16 = [&](std::size_t o) -> std::uint32_t { return o + 2 <= len ? (le ? readLE16(t + o) : readBE16(t + o)) : 0; };
        auto u32 = [&](std::size_t o) -> std::uint32_t { return o + 4 <= len ? (le ? readLE32(t + o) : readBE32(t + o)) : 0; };
        const std::uint32_t ifd = u32(4);
        if (ifd + 2 > len) return;
        const std::uint32_t count = u16(ifd);
        for (std::uint32_t i = 0; i < count; ++i) {
            const std::size_t e = ifd + 2 + 12 * i;
            if (e + 12 > len) return;
            if (u16(e) == 0x0112 && u16(e + 2) == 3) {
                const std::uint32_t o = u16(e + 8);
                if (o >= 1 && o <= 8) orientation = static_cast<int>(o);
            }
        }
    }

    void decodeBlockBaseline(Component& c, std::int16_t* blk)
    {
        const int t = decode(dc[c.td]);
        if (t > 15) fail(bad + "différence DC invalide");
        c.dcPred += receiveExtend(t);
        if (c.dcPred > 32767 || c.dcPred < -32768) fail(bad + "coefficient continu hors limites");
        blk[0] = static_cast<std::int16_t>(c.dcPred * qt[c.tq][0]);
        for (int k = 1; k < 64;) {
            const int rs = decode(ac[c.ta]);
            const int r = rs >> 4, s = rs & 15;
            if (s == 0) {
                if (r != 15) break;
                k += 16;
                continue;
            }
            k += r;
            if (k > 63) fail(bad + "coefficients au-delà du bloc");
            const int z = kZigzag[k];
            blk[z] = static_cast<std::int16_t>(receiveExtend(s) * qt[c.tq][z]);
            ++k;
        }
    }

    // Progressif : les coefficients restent quantifiés jusqu'à la fin (déquantifiés avant l'IDCT).
    void decodeDcFirst(Component& c, std::int16_t* blk, int al)
    {
        const int t = decode(dc[c.td]);
        if (t > 15) fail(bad + "différence DC invalide");
        c.dcPred += receiveExtend(t);
        if (c.dcPred > 32767 || c.dcPred < -32768) fail(bad + "coefficient continu hors limites");
        blk[0] = static_cast<std::int16_t>(c.dcPred * (1 << al));
    }
    void decodeDcRefine(std::int16_t* blk, int al)
    {
        if (bit()) blk[0] = static_cast<std::int16_t>(blk[0] | (1 << al));
    }
    void decodeAcFirst(Component& c, std::int16_t* blk, int ss, int se, int al)
    {
        if (eobrun > 0) {
            --eobrun;
            return;
        }
        for (int k = ss; k <= se;) {
            const int rs = decode(ac[c.ta]);
            const int r = rs >> 4, s = rs & 15;
            if (s == 0) {
                if (r < 15) {
                    eobrun = (1 << r) - 1;
                    if (r) eobrun += bits(r);
                    break;
                }
                k += 16;
                continue;
            }
            k += r;
            if (k > 63) fail(bad + "coefficients au-delà du bloc");
            blk[kZigzag[k]] = static_cast<std::int16_t>(receiveExtend(s) * (1 << al));
            ++k;
        }
    }
    void decodeAcRefine(Component& c, std::int16_t* blk, int ss, int se, int al)
    {
        const int p1 = 1 << al, m1 = -1 * (1 << al);
        int k = ss;
        if (eobrun <= 0) {
            for (; k <= se;) {
                const int rs = decode(ac[c.ta]);
                int r = rs >> 4;
                const int s = rs & 15;
                int value = 0;
                if (s == 0) {
                    if (r < 15) {
                        eobrun = (1 << r);
                        if (r) eobrun += bits(r);
                        break;   // la bande de fin : affinée ci-dessous
                    }
                    // ZRL : seize zéros (r = 15), en affinant au passage les coefficients déjà non nuls
                } else {
                    if (s != 1) fail(bad + "affinage AC invalide");
                    value = bit() ? p1 : m1;
                }
                while (k <= se) {
                    std::int16_t& coef = blk[kZigzag[k]];
                    if (coef != 0) {
                        if (bit() && (coef & p1) == 0) coef = static_cast<std::int16_t>(coef >= 0 ? coef + p1 : coef + m1);
                    } else {
                        if (r == 0) {
                            if (value) coef = static_cast<std::int16_t>(value);
                            ++k;
                            break;
                        }
                        --r;
                    }
                    ++k;
                }
            }
        }
        if (eobrun > 0) {
            for (; k <= se; ++k) {
                std::int16_t& coef = blk[kZigzag[k]];
                if (coef != 0 && bit() && (coef & p1) == 0) coef = static_cast<std::int16_t>(coef >= 0 ? coef + p1 : coef + m1);
            }
            --eobrun;
        }
    }

    void readScan()
    {
        const int n = byte();
        if (n < 1 || n > 4) fail(bad + "parcours de " + std::to_string(n) + " composantes");
        std::vector<int> order;
        for (int i = 0; i < n; ++i) {
            const int id = byte();
            const int t = byte();
            int found = -1;
            for (std::size_t k = 0; k < comps.size(); ++k)
                if (comps[k].id == id) found = static_cast<int>(k);
            if (found < 0) fail(bad + "composante " + std::to_string(id) + " inconnue");
            comps[static_cast<std::size_t>(found)].td = (t >> 4) & 3;
            comps[static_cast<std::size_t>(found)].ta = t & 3;
            order.push_back(found);
        }
        const int ss = byte(), se = byte();
        const int ahal = byte();
        const int ah = ahal >> 4, al = ahal & 15;
        if (progressive) {
            if (ss > se || se > 63 || (ss == 0 && se != 0) || (ss > 0 && n != 1) || al > 13) fail(bad + "parcours progressif invalide");
        }
        resetEntropy();
        int restartCount = 0;
        std::int64_t remaining = 0;   // les unités qui restent : pas de relance après la dernière
        auto handleRestart = [&]() {
            --remaining;
            if (restartInterval && ++restartCount == restartInterval && remaining > 0) {
                restartCount = 0;
                restart();
            }
        };
        auto blockAt = [](Component& c, int bx, int by) { return &c.coef[(static_cast<std::size_t>(by) * static_cast<std::size_t>(c.paddedW) + static_cast<std::size_t>(bx)) * 64]; };
        auto decodeOne = [&](Component& c, std::int16_t* blk) {
            if (!progressive) decodeBlockBaseline(c, blk);
            else if (ss == 0) {
                if (ah == 0) decodeDcFirst(c, blk, al);
                else decodeDcRefine(blk, al);
            } else {
                if (ah == 0) decodeAcFirst(c, blk, ss, se, al);
                else decodeAcRefine(c, blk, ss, se, al);
            }
        };
        if (n == 1) {
            // Non entrelacé : les blocs de la composante, sans le remplissage des MCU.
            Component& c = comps[static_cast<std::size_t>(order[0])];
            remaining = std::int64_t(c.blocksW) * c.blocksH;
            for (int by = 0; by < c.blocksH; ++by)
                for (int bx = 0; bx < c.blocksW; ++bx) {
                    decodeOne(c, blockAt(c, bx, by));
                    handleRestart();
                }
        } else {
            remaining = std::int64_t(mcusX) * mcusY;
            for (int my = 0; my < mcusY; ++my)
                for (int mx = 0; mx < mcusX; ++mx) {
                    for (int ci : order) {
                        Component& c = comps[static_cast<std::size_t>(ci)];
                        for (int v = 0; v < c.v; ++v)
                            for (int h = 0; h < c.h; ++h) decodeOne(c, blockAt(c, mx * c.h + h, my * c.v + v));
                    }
                    handleRestart();
                }
        }
        // Jusqu'au marqueur suivant.
        if (hitMarker) {
            // pos est sur l'octet FF du marqueur
        } else {
            while (pos + 1 < size && !(data[pos] == 0xFF && data[pos + 1] != 0 && !(data[pos + 1] >= 0xD0 && data[pos + 1] <= 0xD7))) ++pos;
        }
        while (pos < size && data[pos] != 0xFF) ++pos;
    }

    void finish(Raster& out);
    void read();
};

// IDCT 8 × 8 en flottants, séparable (cosinus tabulés).
void idct8x8(const float* in, std::uint8_t* out, int outStride)
{
    static const auto table = [] {
        std::array<float, 64> t{};
        for (int x = 0; x < 8; ++x)
            for (int u = 0; u < 8; ++u) t[static_cast<std::size_t>(x * 8 + u)] = static_cast<float>((u == 0 ? std::sqrt(0.125) : 0.5) * std::cos((2 * x + 1) * u * kPi / 16));
        return t;
    }();
    float tmp[64];
    for (int y = 0; y < 8; ++y)   // les colonnes : tmp[y][u] = Σ_v C(v) F(v,u) cos(...)
        for (int u = 0; u < 8; ++u) {
            float s = 0;
            for (int v = 0; v < 8; ++v) s += table[static_cast<std::size_t>(y * 8 + v)] * in[v * 8 + u];
            tmp[y * 8 + u] = s;
        }
    for (int y = 0; y < 8; ++y)
        for (int x = 0; x < 8; ++x) {
            float s = 0;
            for (int u = 0; u < 8; ++u) s += table[static_cast<std::size_t>(x * 8 + u)] * tmp[y * 8 + u];
            const int v = static_cast<int>(std::lround(s + 128.0f));
            out[y * outStride + x] = clamp8i(v);
        }
}

void JpegReader::read()
{
    if (size < 4 || data[0] != 0xFF || data[1] != 0xD8) fail("ce n'est pas un JPEG");
    pos = 2;
    // Sans segment DHT, les tables standard (0.51) : une table que le fichier définit les remplace.
    (void)dc[0].build(kDcLumCounts, kDcLumValues, 12);
    (void)dc[1].build(kDcChromCounts, kDcChromValues, 12);
    (void)ac[0].build(kAcLumCounts, kAcLumValues, 162);
    (void)ac[1].build(kAcChromCounts, kAcChromValues, 162);
    bool sawScan = false;
    for (;;) {
        // Le marqueur suivant (des FF de remplissage permis).
        while (pos < size && data[pos] != 0xFF) ++pos;
        while (pos < size && data[pos] == 0xFF) ++pos;
        if (pos >= size) {
            if (sawScan) break;   // EOI manquant : on garde ce qui est lu
            fail(bad + "fichier tronqué");
        }
        const int m = data[pos++];
        if (m == 0xD9) break;                         // EOI
        if (m == 0xD8 || (m >= 0xD0 && m <= 0xD7) || m == 0x01 || m == 0x00) continue;
        const std::size_t len = word();
        if (len < 2 || pos + len - 2 > size) fail(bad + "segment tronqué");
        const std::size_t end = pos + len - 2;
        if (m == 0xC0 || m == 0xC1 || m == 0xC2) readSof(m);
        else if (m == 0xC3 || (m >= 0xC5 && m <= 0xC7)) fail("ce JPEG est sans perte ou hiérarchique, que Filaire ne lit pas");
        else if (m >= 0xC9 && m <= 0xCF && m != 0xCC) fail("ce JPEG utilise le codage arithmétique, que Filaire ne lit pas");
        else if (m == 0xC4) readDht(end);
        else if (m == 0xDB) readDqt(end);
        else if (m == 0xDD) restartInterval = word();
        else if (m >= 0xE0 && m <= 0xEF) readApp(m - 0xE0, end);
        else if (m == 0xDA) {
            if (!seenFrame) fail(bad + "parcours avant l'en-tête de l'image");
            readScan();
            sawScan = true;
            continue;   // pos est déjà sur le marqueur suivant
        }
        pos = end;
    }
    if (!seenFrame || !sawScan) fail(bad + "pas de données d'image");
}

// Les composantes reconstruites, puis la couleur.
void JpegReader::finish(Raster& out)
{
    for (Component& c : comps) {
        if (!qtPresent[c.tq]) fail(bad + "table de quantification " + std::to_string(c.tq) + " absente");
        const std::size_t pw = static_cast<std::size_t>(c.paddedW) * 8;
        c.plane.assign(pw * static_cast<std::size_t>(c.paddedH) * 8, 0);
        float in[64];
        for (int by = 0; by < c.paddedH; ++by)
            for (int bx = 0; bx < c.paddedW; ++bx) {
                const std::int16_t* blk = &c.coef[(static_cast<std::size_t>(by) * static_cast<std::size_t>(c.paddedW) + static_cast<std::size_t>(bx)) * 64];
                for (int i = 0; i < 64; ++i) in[i] = progressive ? static_cast<float>(blk[i]) * static_cast<float>(qt[c.tq][i]) : static_cast<float>(blk[i]);
                idct8x8(in, &c.plane[static_cast<std::size_t>(by) * 8 * pw + static_cast<std::size_t>(bx) * 8], static_cast<int>(pw));
            }
        std::vector<std::int16_t>().swap(c.coef);
    }
    out = sized(width, height);
    const std::size_t W = static_cast<std::size_t>(width), H = static_cast<std::size_t>(height);
    // Chaque composante à la taille de l'image : sur-échantillonnage « lissé » de libjpeg pour 2 × 1 et 2 × 2, répété
    // pour les autres facteurs.
    std::vector<std::vector<std::uint8_t>> full(comps.size());
    for (std::size_t ci = 0; ci < comps.size(); ++ci) {
        Component& c = comps[ci];
        const std::size_t pw = static_cast<std::size_t>(c.paddedW) * 8;
        const std::size_t cw = static_cast<std::size_t>(c.width), ch = static_cast<std::size_t>(c.height);
        std::vector<std::uint8_t>& f = full[ci];
        f.assign(W * H, 0);
        const int fx = hmax / c.h, fy = vmax / c.v;
        const bool exact = hmax % c.h == 0 && vmax % c.v == 0;
        if (c.h == hmax && c.v == vmax) {
            for (std::size_t y = 0; y < H; ++y) std::memcpy(&f[y * W], &c.plane[y * pw], W);
        } else if (exact && fx == 2 && fy == 1 && cw >= 2) {
            for (std::size_t y = 0; y < H; ++y) {
                const std::uint8_t* in = &c.plane[y * pw];
                std::vector<std::uint8_t> line(cw * 2);
                line[0] = in[0];
                line[1] = static_cast<std::uint8_t>((in[0] * 3 + in[1] + 2) >> 2);
                for (std::size_t x = 1; x + 1 < cw; ++x) {
                    const int v = in[x] * 3;
                    line[2 * x] = static_cast<std::uint8_t>((v + in[x - 1] + 1) >> 2);
                    line[2 * x + 1] = static_cast<std::uint8_t>((v + in[x + 1] + 2) >> 2);
                }
                line[2 * (cw - 1)] = static_cast<std::uint8_t>((in[cw - 1] * 3 + in[cw - 2] + 1) >> 2);
                line[2 * (cw - 1) + 1] = in[cw - 1];
                std::memcpy(&f[y * W], line.data(), W);
            }
        } else if (exact && fx == 2 && fy == 2 && cw >= 2) {
            std::vector<std::uint8_t> line(cw * 2);
            for (std::size_t y = 0; y < H; ++y) {
                const std::size_t iy = y / 2;
                const std::size_t other = (y & 1) ? (std::min)(iy + 1, ch - 1) : (iy ? iy - 1 : 0);
                const std::uint8_t* in0 = &c.plane[iy * pw];
                const std::uint8_t* in1 = &c.plane[other * pw];
                int thiscol = in0[0] * 3 + in1[0];
                int nextcol = in0[1] * 3 + in1[1];
                line[0] = static_cast<std::uint8_t>((thiscol * 4 + 8) >> 4);
                line[1] = static_cast<std::uint8_t>((thiscol * 3 + nextcol + 7) >> 4);
                int lastcol = thiscol;
                thiscol = nextcol;
                for (std::size_t x = 1; x + 1 < cw; ++x) {
                    nextcol = in0[x + 1] * 3 + in1[x + 1];
                    line[2 * x] = static_cast<std::uint8_t>((thiscol * 3 + lastcol + 8) >> 4);
                    line[2 * x + 1] = static_cast<std::uint8_t>((thiscol * 3 + nextcol + 7) >> 4);
                    lastcol = thiscol;
                    thiscol = nextcol;
                }
                line[2 * (cw - 1)] = static_cast<std::uint8_t>((thiscol * 3 + lastcol + 8) >> 4);
                line[2 * (cw - 1) + 1] = static_cast<std::uint8_t>((thiscol * 4 + 7) >> 4);
                std::memcpy(&f[y * W], line.data(), W);
            }
        } else {
            for (std::size_t y = 0; y < H; ++y) {
                const std::size_t sy = (std::min)(y * static_cast<std::size_t>(c.v) / static_cast<std::size_t>(vmax), ch - 1);
                for (std::size_t x = 0; x < W; ++x) {
                    const std::size_t sx = (std::min)(x * static_cast<std::size_t>(c.h) / static_cast<std::size_t>(hmax), cw - 1);
                    f[y * W + x] = c.plane[sy * pw + sx];
                }
            }
        }
        std::vector<std::uint8_t>().swap(c.plane);
    }
    std::uint8_t* px = out.rgba.data();
    const std::size_t n = W * H;
    if (comps.size() == 1) {
        for (std::size_t i = 0; i < n; ++i) {
            px[4 * i] = px[4 * i + 1] = px[4 * i + 2] = full[0][i];
            px[4 * i + 3] = 255;
        }
    } else if (comps.size() == 3) {
        // RVB sans conversion : le marqueur Adobe le dit (transformation 0), ou les composantes s'appellent R, G, B.
        const bool rgb = adobeTransform == 0 || (!jfif && adobeTransform < 0 && comps[0].id == 'R' && comps[1].id == 'G' && comps[2].id == 'B');
        for (std::size_t i = 0; i < n; ++i) {
            if (rgb) {
                px[4 * i] = full[0][i];
                px[4 * i + 1] = full[1][i];
                px[4 * i + 2] = full[2][i];
            } else {
                const double y = full[0][i], cb = full[1][i] - 128.0, cr = full[2][i] - 128.0;
                px[4 * i] = clamp8(y + 1.402 * cr);
                px[4 * i + 1] = clamp8(y - 0.344136 * cb - 0.714136 * cr);
                px[4 * i + 2] = clamp8(y + 1.772 * cb);
            }
            px[4 * i + 3] = 255;
        }
    } else {
        // CMJN, ou YCCK (Adobe, transformation 2), stockés inversés comme le fait Adobe.
        const bool ycck = adobeTransform == 2;
        for (std::size_t i = 0; i < n; ++i) {
            double c1 = full[0][i], c2 = full[1][i], c3 = full[2][i];
            const double k = full[3][i];
            if (ycck) {
                const double y = c1, cb = c2 - 128.0, cr = c3 - 128.0;
                c1 = 255.0 - (std::min)(255.0, (std::max)(0.0, y + 1.402 * cr));
                c2 = 255.0 - (std::min)(255.0, (std::max)(0.0, y - 0.344136 * cb - 0.714136 * cr));
                c3 = 255.0 - (std::min)(255.0, (std::max)(0.0, y + 1.772 * cb));
            }
            px[4 * i] = clamp8(c1 * k / 255.0);
            px[4 * i + 1] = clamp8(c2 * k / 255.0);
            px[4 * i + 2] = clamp8(c3 * k / 255.0);
            px[4 * i + 3] = 255;
        }
    }
}

// L'orientation EXIF (1 à 8) appliquée : l'image telle qu'on doit la voir.
Raster orient(const Raster& r, int orientation)
{
    switch (orientation) {
        case 2: return flip(r, true);
        case 3: return rotate(r, 2);
        case 4: return flip(r, false);
        case 5: return flip(rotate(r, 1), true);    // transposée
        case 6: return rotate(r, 1);
        case 7: return flip(rotate(r, 3), true);    // transposée inverse
        case 8: return rotate(r, 3);
        default: return r;
    }
}

// ------------------------------------------------------------------------------------------------------------------
// JPEG : écriture (classique, tables standard de l'annexe K)
// ------------------------------------------------------------------------------------------------------------------

const std::uint8_t kStdLuminanceQ[64] = {16, 11, 10, 16, 24,  40,  51,  61,  12, 12, 14, 19, 26,  58,  60,  55,  14, 13, 16, 24, 40,  57,
                                         69, 56, 14, 17, 22,  29,  51,  87,  80, 62, 18, 22, 37,  56,  68,  109, 103, 77, 24, 35, 55,  64,
                                         81, 104, 113, 92, 49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99};
const std::uint8_t kStdChrominanceQ[64] = {17, 18, 24, 47, 99, 99, 99, 99, 18, 21, 26, 66, 99, 99, 99, 99, 24, 26, 56, 99, 99, 99,
                                           99, 99, 47, 66, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99,
                                           99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99};
struct EncodeTable {
    std::uint16_t code[256] = {};
    std::uint8_t size[256] = {};
    void build(const std::uint8_t counts[16], const std::uint8_t* values)
    {
        int code_ = 0, k = 0;
        for (int len = 1; len <= 16; ++len) {
            for (int i = 0; i < counts[len - 1]; ++i) {
                code[values[k]] = static_cast<std::uint16_t>(code_);
                size[values[k]] = static_cast<std::uint8_t>(len);
                ++code_;
                ++k;
            }
            code_ <<= 1;
        }
    }
};

struct JpegWriter {
    std::vector<std::uint8_t>& out;
    std::uint32_t buffer = 0;
    int count = 0;
    explicit JpegWriter(std::vector<std::uint8_t>& o) : out(o) {}
    void bits(std::uint32_t v, int n)
    {
        while (n > 0) {
            const int take = (std::min)(n, 24 - count);
            buffer = (buffer << take) | ((v >> (n - take)) & ((1u << take) - 1));
            count += take;
            n -= take;
            while (count >= 8) {
                const std::uint8_t b = static_cast<std::uint8_t>(buffer >> (count - 8));
                out.push_back(b);
                if (b == 0xFF) out.push_back(0);
                count -= 8;
            }
        }
    }
    void flush()
    {
        if (count > 0) bits((1u << (8 - count)) - 1, 8 - count);   // des 1 pour finir l'octet
    }
};

int bitLength(int v)
{
    v = std::abs(v);
    int n = 0;
    while (v) {
        ++n;
        v >>= 1;
    }
    return n;
}

void fdct8x8(const float* in, float* out)
{
    static const auto table = [] {
        std::array<float, 64> t{};
        for (int u = 0; u < 8; ++u)
            for (int x = 0; x < 8; ++x) t[static_cast<std::size_t>(u * 8 + x)] = static_cast<float>((u == 0 ? std::sqrt(0.125) : 0.5) * std::cos((2 * x + 1) * u * kPi / 16));
        return t;
    }();
    float tmp[64];
    for (int y = 0; y < 8; ++y)
        for (int u = 0; u < 8; ++u) {
            float s = 0;
            for (int x = 0; x < 8; ++x) s += table[static_cast<std::size_t>(u * 8 + x)] * in[y * 8 + x];
            tmp[y * 8 + u] = s;
        }
    for (int v = 0; v < 8; ++v)
        for (int u = 0; u < 8; ++u) {
            float s = 0;
            for (int y = 0; y < 8; ++y) s += table[static_cast<std::size_t>(v * 8 + y)] * tmp[y * 8 + u];
            out[v * 8 + u] = s;
        }
}

}  // namespace

Raster decodeJpeg(const std::uint8_t* data, std::size_t size)
{
    JpegReader j(data, size);
    j.read();
    Raster r;
    j.finish(r);
    return orient(r, j.orientation);
}

std::vector<std::uint8_t> encodeJpeg(const Raster& r, int quality)
{
    if (r.width <= 0 || r.height <= 0) fail("une image vide ne s'écrit pas");
    if (r.width > 65535 || r.height > 65535) fail("un JPEG a 65 535 pixels de côté au plus");
    quality = (std::min)(100, (std::max)(1, quality));
    const int scale = quality < 50 ? 5000 / quality : 200 - 2 * quality;
    std::uint8_t ql[64], qc[64];   // dans l'ordre naturel
    for (int i = 0; i < 64; ++i) {
        ql[i] = static_cast<std::uint8_t>((std::min)(255, (std::max)(1, (kStdLuminanceQ[i] * scale + 50) / 100)));
        qc[i] = static_cast<std::uint8_t>((std::min)(255, (std::max)(1, (kStdChrominanceQ[i] * scale + 50) / 100)));
    }
    const bool isGray = gray(r);
    const int ncomp = isGray ? 1 : 3;
    const bool sub = !isGray && quality < 100;   // 4:2:0, sauf en qualité 100
    const int hmax = sub ? 2 : 1, vmax = sub ? 2 : 1;
    std::vector<std::uint8_t> out = {0xFF, 0xD8};
    // APP0 JFIF
    out.insert(out.end(), {0xFF, 0xE0, 0x00, 0x10, 'J', 'F', 'I', 'F', 0x00, 0x01, 0x01, 0x00, 0x00, 0x01, 0x00, 0x01, 0x00, 0x00});
    auto dqt = [&](int id, const std::uint8_t* q) {
        out.insert(out.end(), {0xFF, 0xDB, 0x00, 0x43, static_cast<std::uint8_t>(id)});
        for (int i = 0; i < 64; ++i) out.push_back(q[kZigzag[i]]);
    };
    dqt(0, ql);
    if (!isGray) dqt(1, qc);
    out.insert(out.end(), {0xFF, 0xC0});
    putBE16(out, static_cast<std::uint32_t>(8 + 3 * ncomp));
    out.push_back(8);
    putBE16(out, static_cast<std::uint32_t>(r.height));
    putBE16(out, static_cast<std::uint32_t>(r.width));
    out.push_back(static_cast<std::uint8_t>(ncomp));
    out.insert(out.end(), {1, static_cast<std::uint8_t>((hmax << 4) | vmax), 0});
    if (!isGray) {
        out.insert(out.end(), {2, 0x11, 1});
        out.insert(out.end(), {3, 0x11, 1});
    }
    auto dht = [&](int tc, const std::uint8_t* counts, const std::uint8_t* values) {
        int total = 0;
        for (int i = 0; i < 16; ++i) total += counts[i];
        out.insert(out.end(), {0xFF, 0xC4});
        putBE16(out, static_cast<std::uint32_t>(3 + 16 + total));
        out.push_back(static_cast<std::uint8_t>(tc));
        out.insert(out.end(), counts, counts + 16);
        out.insert(out.end(), values, values + total);
    };
    dht(0x00, kDcLumCounts, kDcLumValues);
    dht(0x10, kAcLumCounts, kAcLumValues);
    if (!isGray) {
        dht(0x01, kDcChromCounts, kDcChromValues);
        dht(0x11, kAcChromCounts, kAcChromValues);
    }
    out.insert(out.end(), {0xFF, 0xDA});
    putBE16(out, static_cast<std::uint32_t>(6 + 2 * ncomp));
    out.push_back(static_cast<std::uint8_t>(ncomp));
    out.insert(out.end(), {1, 0x00});
    if (!isGray) {
        out.insert(out.end(), {2, 0x11});
        out.insert(out.end(), {3, 0x11});
    }
    out.insert(out.end(), {0, 63, 0});
    EncodeTable dcL, acL, dcC, acC;
    dcL.build(kDcLumCounts, kDcLumValues);
    acL.build(kAcLumCounts, kAcLumValues);
    dcC.build(kDcChromCounts, kDcChromValues);
    acC.build(kAcChromCounts, kAcChromValues);
    JpegWriter jw(out);
    // Les plans Y, Cb, Cr à la taille de l'image (les bords répétés au-delà).
    const int W = r.width, H = r.height;
    auto at = [&](int x, int y) { return &r.rgba[(static_cast<std::size_t>((std::min)(y, H - 1)) * static_cast<std::size_t>(W) + static_cast<std::size_t>((std::min)(x, W - 1))) * 4]; };
    auto ycc = [](const std::uint8_t* p, float& y, float& cb, float& cr) {
        const float R = p[0], G = p[1], B = p[2];
        y = 0.299f * R + 0.587f * G + 0.114f * B;
        cb = -0.168736f * R - 0.331264f * G + 0.5f * B + 128.0f;
        cr = 0.5f * R - 0.418688f * G - 0.081312f * B + 128.0f;
    };
    int predY = 0, predCb = 0, predCr = 0;
    auto encodeBlock = [&](const float* block, const std::uint8_t* q, int& pred, const EncodeTable& dct, const EncodeTable& act) {
        float coef[64];
        fdct8x8(block, coef);
        int zz[64];
        for (int i = 0; i < 64; ++i) {
            const int n = kZigzag[i];
            zz[i] = static_cast<int>(std::lround(coef[n] / q[n]));
        }
        const int diff = zz[0] - pred;
        pred = zz[0];
        const int s = bitLength(diff);
        jw.bits(dct.code[s], dct.size[s]);
        if (s) jw.bits(static_cast<std::uint32_t>(diff < 0 ? diff + (1 << s) - 1 : diff), s);
        int run = 0;
        for (int k = 1; k < 64; ++k) {
            const int v = zz[k];
            if (v == 0) {
                ++run;
                continue;
            }
            while (run > 15) {
                jw.bits(act.code[0xF0], act.size[0xF0]);
                run -= 16;
            }
            const int sz = bitLength(v);
            const int rs = (run << 4) | sz;
            jw.bits(act.code[rs], act.size[rs]);
            jw.bits(static_cast<std::uint32_t>(v < 0 ? v + (1 << sz) - 1 : v), sz);
            run = 0;
        }
        if (run > 0) jw.bits(act.code[0], act.size[0]);
    };
    const int mcuW = 8 * hmax, mcuH = 8 * vmax;
    float by[4][64], bcb[64], bcr[64];
    for (int my = 0; my < H; my += mcuH)
        for (int mx = 0; mx < W; mx += mcuW) {
            if (isGray) {
                for (int y = 0; y < 8; ++y)
                    for (int x = 0; x < 8; ++x) by[0][y * 8 + x] = static_cast<float>(at(mx + x, my + y)[0]) - 128.0f;
                encodeBlock(by[0], ql, predY, dcL, acL);
                continue;
            }
            // Les quatre blocs Y (ou un seul), puis Cb et Cr moyennés sur 2 × 2 en 4:2:0.
            float cbs[16][16], crs[16][16];
            for (int y = 0; y < mcuH; ++y)
                for (int x = 0; x < mcuW; ++x) {
                    float Y, Cb, Cr;
                    ycc(at(mx + x, my + y), Y, Cb, Cr);
                    by[(y / 8) * hmax + (x / 8)][(y % 8) * 8 + (x % 8)] = Y - 128.0f;
                    cbs[y][x] = Cb;
                    crs[y][x] = Cr;
                }
            for (int b = 0; b < hmax * vmax; ++b) encodeBlock(by[b], ql, predY, dcL, acL);
            for (int y = 0; y < 8; ++y)
                for (int x = 0; x < 8; ++x) {
                    if (sub) {
                        bcb[y * 8 + x] = (cbs[2 * y][2 * x] + cbs[2 * y][2 * x + 1] + cbs[2 * y + 1][2 * x] + cbs[2 * y + 1][2 * x + 1]) / 4.0f - 128.0f;
                        bcr[y * 8 + x] = (crs[2 * y][2 * x] + crs[2 * y][2 * x + 1] + crs[2 * y + 1][2 * x] + crs[2 * y + 1][2 * x + 1]) / 4.0f - 128.0f;
                    } else {
                        bcb[y * 8 + x] = cbs[y][x] - 128.0f;
                        bcr[y * 8 + x] = crs[y][x] - 128.0f;
                    }
                }
            encodeBlock(bcb, qc, predCb, dcC, acC);
            encodeBlock(bcr, qc, predCr, dcC, acC);
        }
    jw.flush();
    out.push_back(0xFF);
    out.push_back(0xD9);
    return out;
}

// ------------------------------------------------------------------------------------------------------------------
// Traitements
// ------------------------------------------------------------------------------------------------------------------

Raster crop(const Raster& r, std::int32_t x, std::int32_t y, std::int32_t width, std::int32_t height)
{
    if (width <= 0 || height <= 0) fail("la zone " + std::to_string(width) + " × " + std::to_string(height) + " est vide");
    const std::int64_t x1 = std::max<std::int64_t>(0, x), y1 = std::max<std::int64_t>(0, y);
    const std::int64_t x2 = std::min<std::int64_t>(r.width, std::int64_t(x) + width), y2 = std::min<std::int64_t>(r.height, std::int64_t(y) + height);
    if (x2 <= x1 || y2 <= y1)
        fail("la zone (" + std::to_string(x) + ", " + std::to_string(y) + ") de " + std::to_string(width) + " × " + std::to_string(height) +
             " est hors de l'image de " + std::to_string(r.width) + " × " + std::to_string(r.height));
    Raster out = sized(static_cast<std::int32_t>(x2 - x1), static_cast<std::int32_t>(y2 - y1));
    for (std::int64_t yy = y1; yy < y2; ++yy)
        std::memcpy(&out.rgba[static_cast<std::size_t>(yy - y1) * static_cast<std::size_t>(out.width) * 4],
                    &r.rgba[(static_cast<std::size_t>(yy) * static_cast<std::size_t>(r.width) + static_cast<std::size_t>(x1)) * 4],
                    static_cast<std::size_t>(out.width) * 4);
    return out;
}

Raster resize(const Raster& r, std::int32_t width, std::int32_t height, bool smooth)
{
    if (width < 0 || height < 0) fail("la taille " + std::to_string(width) + " × " + std::to_string(height) + " est négative");
    if (r.width == 0 || r.height == 0) fail("une image vide ne se redimensionne pas");
    if (width == 0 && height == 0) return r;
    if (width == 0) width = static_cast<std::int32_t>(std::max<std::int64_t>(1, std::llround(double(r.width) * height / r.height)));
    if (height == 0) height = static_cast<std::int32_t>(std::max<std::int64_t>(1, std::llround(double(r.height) * width / r.width)));
    Raster out = sized(width, height);
    const double sx = double(r.width) / width, sy = double(r.height) / height;
    const std::size_t W = static_cast<std::size_t>(r.width);
    if (!smooth) {
        for (std::int32_t y = 0; y < height; ++y) {
            const std::size_t yy = std::min<std::size_t>(static_cast<std::size_t>((y + 0.5) * sy), static_cast<std::size_t>(r.height - 1));
            for (std::int32_t x = 0; x < width; ++x) {
                const std::size_t xx = std::min<std::size_t>(static_cast<std::size_t>((x + 0.5) * sx), W - 1);
                std::memcpy(&out.rgba[(static_cast<std::size_t>(y) * static_cast<std::size_t>(width) + static_cast<std::size_t>(x)) * 4], &r.rgba[(yy * W + xx) * 4], 4);
            }
        }
        return out;
    }
    // Lissé : sur chaque axe, une moyenne pondérée des pixels couverts (réduction), ou une interpolation linéaire
    // (agrandissement) ; les deux axes à la suite. Les couleurs sont pondérées par leur transparence.
    struct Tap {
        std::size_t first;
        std::vector<double> w;
    };
    auto taps = [](std::int32_t from, std::int32_t to) {
        std::vector<Tap> t(static_cast<std::size_t>(to));
        const double scale = double(from) / to;
        for (std::int32_t i = 0; i < to; ++i) {
            Tap& tap = t[static_cast<std::size_t>(i)];
            if (scale > 1) {
                const double a = i * scale, b = (i + 1) * scale;
                const std::int32_t s = static_cast<std::int32_t>(std::floor(a)), e = (std::min)(from, static_cast<std::int32_t>(std::ceil(b)));
                tap.first = static_cast<std::size_t>(s);
                double sum = 0;
                for (std::int32_t k = s; k < e; ++k) {
                    const double cover = std::min<double>(b, k + 1) - std::max<double>(a, k);
                    tap.w.push_back(cover);
                    sum += cover;
                }
                for (double& v : tap.w) v /= sum;
            } else {
                const double c = (i + 0.5) * scale - 0.5;
                std::int32_t s = static_cast<std::int32_t>(std::floor(c));
                const double f = c - s;
                if (s < 0) {
                    tap.first = 0;
                    tap.w = {1.0};
                } else if (s >= from - 1) {
                    tap.first = static_cast<std::size_t>(from - 1);
                    tap.w = {1.0};
                } else {
                    tap.first = static_cast<std::size_t>(s);
                    tap.w = {1 - f, f};
                }
            }
        }
        return t;
    };
    const std::vector<Tap> tx = taps(r.width, width), ty = taps(r.height, height);
    // Horizontal : r.height lignes de width pixels, en flottants prémultipliés.
    std::vector<double> mid(static_cast<std::size_t>(r.height) * static_cast<std::size_t>(width) * 4);
    for (std::int32_t y = 0; y < r.height; ++y)
        for (std::int32_t x = 0; x < width; ++x) {
            const Tap& t = tx[static_cast<std::size_t>(x)];
            double acc[4] = {0, 0, 0, 0};
            for (std::size_t k = 0; k < t.w.size(); ++k) {
                const std::uint8_t* p = &r.rgba[(static_cast<std::size_t>(y) * W + t.first + k) * 4];
                const double a = p[3] / 255.0;
                acc[0] += t.w[k] * p[0] * a;
                acc[1] += t.w[k] * p[1] * a;
                acc[2] += t.w[k] * p[2] * a;
                acc[3] += t.w[k] * p[3];
            }
            double* m = &mid[(static_cast<std::size_t>(y) * static_cast<std::size_t>(width) + static_cast<std::size_t>(x)) * 4];
            for (int c = 0; c < 4; ++c) m[c] = acc[c];
        }
    for (std::int32_t y = 0; y < height; ++y) {
        const Tap& t = ty[static_cast<std::size_t>(y)];
        for (std::int32_t x = 0; x < width; ++x) {
            double acc[4] = {0, 0, 0, 0};
            for (std::size_t k = 0; k < t.w.size(); ++k) {
                const double* m = &mid[((t.first + k) * static_cast<std::size_t>(width) + static_cast<std::size_t>(x)) * 4];
                for (int c = 0; c < 4; ++c) acc[c] += t.w[k] * m[c];
            }
            std::uint8_t* o = &out.rgba[(static_cast<std::size_t>(y) * static_cast<std::size_t>(width) + static_cast<std::size_t>(x)) * 4];
            const double a = acc[3] / 255.0;
            for (int c = 0; c < 3; ++c) o[c] = a > 0 ? clamp8(acc[c] / a) : 0;
            o[3] = clamp8(acc[3]);
        }
    }
    return out;
}

Raster rotate(const Raster& r, int quarterTurns)
{
    quarterTurns = ((quarterTurns % 4) + 4) % 4;
    if (quarterTurns == 0) return r;
    const std::size_t W = static_cast<std::size_t>(r.width), H = static_cast<std::size_t>(r.height);
    Raster out = quarterTurns == 2 ? sized(r.width, r.height) : sized(r.height, r.width);
    const std::size_t OW = static_cast<std::size_t>(out.width);
    for (std::size_t y = 0; y < H; ++y)
        for (std::size_t x = 0; x < W; ++x) {
            std::size_t ox, oy;
            if (quarterTurns == 1) {   // sens des aiguilles d'une montre
                ox = H - 1 - y;
                oy = x;
            } else if (quarterTurns == 2) {
                ox = W - 1 - x;
                oy = H - 1 - y;
            } else {
                ox = y;
                oy = W - 1 - x;
            }
            std::memcpy(&out.rgba[(oy * OW + ox) * 4], &r.rgba[(y * W + x) * 4], 4);
        }
    return out;
}

Raster flip(const Raster& r, bool horizontal)
{
    Raster out = r;
    const std::size_t W = static_cast<std::size_t>(r.width), H = static_cast<std::size_t>(r.height);
    for (std::size_t y = 0; y < H; ++y)
        for (std::size_t x = 0; x < W; ++x) {
            const std::size_t sx = horizontal ? W - 1 - x : x, sy = horizontal ? y : H - 1 - y;
            std::memcpy(&out.rgba[(y * W + x) * 4], &r.rgba[(sy * W + sx) * 4], 4);
        }
    return out;
}

namespace {

// La source (RVBA droite) sur la destination : le mélange « par-dessus » de Porter et Duff.
void blend(std::uint8_t* d, const std::uint8_t* s)
{
    const int sa = s[3];
    if (sa == 255) {
        std::memcpy(d, s, 4);
        return;
    }
    if (sa == 0) return;
    const double a = sa / 255.0, da = d[3] / 255.0;
    const double oa = a + da * (1 - a);
    for (int c = 0; c < 3; ++c) d[c] = clamp8((s[c] * a + d[c] * da * (1 - a)) / oa);
    d[3] = clamp8(oa * 255);
}

double luminance(const std::uint8_t* p) { return 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2]; }

}  // namespace

Raster paste(const Raster& background, const Raster& r, std::int32_t x, std::int32_t y)
{
    Raster out = background;
    for (std::int32_t yy = 0; yy < r.height; ++yy) {
        const std::int64_t dy = std::int64_t(y) + yy;
        if (dy < 0 || dy >= out.height) continue;
        for (std::int32_t xx = 0; xx < r.width; ++xx) {
            const std::int64_t dx = std::int64_t(x) + xx;
            if (dx < 0 || dx >= out.width) continue;
            blend(&out.rgba[(static_cast<std::size_t>(dy) * static_cast<std::size_t>(out.width) + static_cast<std::size_t>(dx)) * 4],
                  &r.rgba[(static_cast<std::size_t>(yy) * static_cast<std::size_t>(r.width) + static_cast<std::size_t>(xx)) * 4]);
        }
    }
    return out;
}

Raster grayscale(const Raster& r)
{
    Raster out = r;
    for (std::size_t i = 0; i < out.rgba.size(); i += 4) {
        const std::uint8_t g = clamp8(luminance(&r.rgba[i]));
        out.rgba[i] = out.rgba[i + 1] = out.rgba[i + 2] = g;
    }
    return out;
}

Raster threshold(const Raster& r, int level, int* used)
{
    int t = level;
    if (t < 0) {
        // Otsu : le seuil qui sépare le mieux les deux classes de l'histogramme de la luminance.
        const std::vector<std::uint32_t> hist = histogram(r, 0);
        const double total = static_cast<double>(pixelCount(r));
        double sum = 0;
        for (int i = 0; i < 256; ++i) sum += i * double(hist[static_cast<std::size_t>(i)]);
        double sumB = 0, wB = 0, best = -1;
        t = 128;
        for (int i = 0; i < 256; ++i) {
            wB += hist[static_cast<std::size_t>(i)];
            if (wB == 0) continue;
            const double wF = total - wB;
            if (wF == 0) break;
            sumB += i * double(hist[static_cast<std::size_t>(i)]);
            const double mB = sumB / wB, mF = (sum - sumB) / wF;
            const double between = wB * wF * (mB - mF) * (mB - mF);
            if (between > best) {
                best = between;
                t = i + 1;   // blanc à partir de i + 1 : la classe sombre va jusqu'à i compris
            }
        }
    }
    t = (std::min)(256, (std::max)(0, t));
    if (used) *used = t;
    Raster out = r;
    for (std::size_t i = 0; i < out.rgba.size(); i += 4) {
        const std::uint8_t v = clamp8(luminance(&r.rgba[i])) >= t ? 255 : 0;
        out.rgba[i] = out.rgba[i + 1] = out.rgba[i + 2] = v;
    }
    return out;
}

Raster brightnessContrast(const Raster& r, double brightness, double contrast)
{
    brightness = (std::min)(100.0, (std::max)(-100.0, brightness));
    contrast = (std::min)(100.0, (std::max)(-100.0, contrast));
    const double c = contrast * 2.55;
    const double factor = (259.0 * (c + 255.0)) / (255.0 * (259.0 - c));
    std::uint8_t lut[256];
    for (int v = 0; v < 256; ++v) lut[v] = clamp8(factor * (v + brightness * 2.55 - 128.0) + 128.0);
    Raster out = r;
    for (std::size_t i = 0; i < out.rgba.size(); i += 4)
        for (int k = 0; k < 3; ++k) out.rgba[i + static_cast<std::size_t>(k)] = lut[r.rgba[i + static_cast<std::size_t>(k)]];
    return out;
}

Raster blur(const Raster& r, double radius)
{
    if (!(radius > 0) || r.width == 0) return r;
    radius = (std::min)(radius, 2000.0);
    // Trois passes d'un flou en boîte de rayon fractionnaire, sur chaque axe : la gaussienne d'écart type « radius »,
    // à très peu près (Gwosdek et al., 2011 ; la méthode de Pillow), en un temps qui ne dépend pas du rayon.
    const int passes = 3;
    const double sigma2 = radius * radius / passes;
    const double L = std::sqrt(12.0 * sigma2 + 1.0);
    const double l = std::floor((L - 1.0) / 2.0);
    const double a = (2 * l + 1) * (l * (l + 1) - 3 * sigma2) / (6 * (sigma2 - (l + 1) * (l + 1)));
    const double box = l + a;
    const int ri = static_cast<int>(box);
    const double ww = 1.0 / (2 * box + 1);                     // le poids des 2 ri + 1 pixels de la boîte
    const double fw = (1.0 - (2 * ri + 1) * ww) / 2;           // celui des deux pixels du bord, en partie couverts
    const std::int32_t W = r.width, H = r.height;
    // Prémultiplié par la transparence, pour qu'un pixel transparent ne teinte pas ses voisins.
    std::vector<double> img(static_cast<std::size_t>(W) * static_cast<std::size_t>(H) * 4);
    for (std::size_t i = 0; i < pixelCount(r); ++i) {
        const double al = r.rgba[4 * i + 3] / 255.0;
        for (int c = 0; c < 3; ++c) img[4 * i + static_cast<std::size_t>(c)] = r.rgba[4 * i + static_cast<std::size_t>(c)] * al;
        img[4 * i + 3] = r.rgba[4 * i + 3];
    }
    // Une ligne (ou une colonne) de n pixels, de step en step dans img : trois passes.
    std::vector<double> line, out;
    auto blurLine = [&](std::size_t first, std::size_t step, std::int32_t n) {
        line.resize(static_cast<std::size_t>(n) * 4);
        out.resize(line.size());
        for (std::int32_t i = 0; i < n; ++i)
            for (int c = 0; c < 4; ++c) line[static_cast<std::size_t>(i) * 4 + static_cast<std::size_t>(c)] = img[first + static_cast<std::size_t>(i) * step + static_cast<std::size_t>(c)];
        auto at = [&](std::int64_t i, int c) { return line[static_cast<std::size_t>(std::min<std::int64_t>(n - 1, std::max<std::int64_t>(0, i))) * 4 + static_cast<std::size_t>(c)]; };
        for (int p = 0; p < passes; ++p) {
            for (int c = 0; c < 4; ++c) {
                double sum = 0;
                for (std::int64_t k = -ri; k <= ri; ++k) sum += at(k, c);
                for (std::int32_t x = 0; x < n; ++x) {
                    out[static_cast<std::size_t>(x) * 4 + static_cast<std::size_t>(c)] = sum * ww + (at(std::int64_t(x) - ri - 1, c) + at(std::int64_t(x) + ri + 1, c)) * fw;
                    sum += at(std::int64_t(x) + ri + 1, c) - at(std::int64_t(x) - ri, c);
                }
            }
            std::swap(line, out);
        }
        for (std::int32_t i = 0; i < n; ++i)
            for (int c = 0; c < 4; ++c) img[first + static_cast<std::size_t>(i) * step + static_cast<std::size_t>(c)] = line[static_cast<std::size_t>(i) * 4 + static_cast<std::size_t>(c)];
    };
    for (std::int32_t y = 0; y < H; ++y) blurLine(static_cast<std::size_t>(y) * static_cast<std::size_t>(W) * 4, 4, W);
    for (std::int32_t x = 0; x < W; ++x) blurLine(static_cast<std::size_t>(x) * 4, static_cast<std::size_t>(W) * 4, H);
    Raster result = sized(W, H);
    for (std::size_t i = 0; i < pixelCount(r); ++i) {
        const double al = img[4 * i + 3] / 255.0;
        for (int c = 0; c < 3; ++c) result.rgba[4 * i + static_cast<std::size_t>(c)] = al > 0 ? clamp8(img[4 * i + static_cast<std::size_t>(c)] / al) : 0;
        result.rgba[4 * i + 3] = clamp8(img[4 * i + 3]);
    }
    return result;
}

Raster edges(const Raster& r)
{
    const std::int32_t W = r.width, H = r.height;
    Raster out = sized(W, H);
    std::vector<double> lum(pixelCount(r));
    for (std::size_t i = 0; i < lum.size(); ++i) lum[i] = luminance(&r.rgba[4 * i]);
    auto L = [&](std::int32_t x, std::int32_t y) {
        x = (std::min)(W - 1, (std::max)(0, x));
        y = (std::min)(H - 1, (std::max)(0, y));
        return lum[static_cast<std::size_t>(y) * static_cast<std::size_t>(W) + static_cast<std::size_t>(x)];
    };
    for (std::int32_t y = 0; y < H; ++y)
        for (std::int32_t x = 0; x < W; ++x) {
            const double gx = -L(x - 1, y - 1) - 2 * L(x - 1, y) - L(x - 1, y + 1) + L(x + 1, y - 1) + 2 * L(x + 1, y) + L(x + 1, y + 1);
            const double gy = -L(x - 1, y - 1) - 2 * L(x, y - 1) - L(x + 1, y - 1) + L(x - 1, y + 1) + 2 * L(x, y + 1) + L(x + 1, y + 1);
            const std::uint8_t v = clamp8(std::sqrt(gx * gx + gy * gy));
            std::uint8_t* o = &out.rgba[(static_cast<std::size_t>(y) * static_cast<std::size_t>(W) + static_cast<std::size_t>(x)) * 4];
            o[0] = o[1] = o[2] = v;
            o[3] = 255;
        }
    return out;
}

Raster negative(const Raster& r)
{
    Raster out = r;
    for (std::size_t i = 0; i < out.rgba.size(); i += 4)
        for (int k = 0; k < 3; ++k) out.rgba[i + static_cast<std::size_t>(k)] = static_cast<std::uint8_t>(255 - r.rgba[i + static_cast<std::size_t>(k)]);
    return out;
}

std::vector<std::uint32_t> histogram(const Raster& r, int channel)
{
    std::vector<std::uint32_t> h(256, 0);
    for (std::size_t i = 0; i < r.rgba.size(); i += 4) {
        const std::uint8_t v = channel == 0 ? clamp8(luminance(&r.rgba[i])) : r.rgba[i + static_cast<std::size_t>((std::min)(3, (std::max)(0, channel - 1)))];
        h[v]++;
    }
    return h;
}

Difference compare(const Raster& a, const Raster& b)
{
    if (a.width != b.width || a.height != b.height)
        fail("les deux images n'ont pas la même taille : " + std::to_string(a.width) + " × " + std::to_string(a.height) + " et " +
             std::to_string(b.width) + " × " + std::to_string(b.height));
    Difference d;
    d.image = sized(a.width, a.height);
    double sum = 0;
    for (std::size_t i = 0; i < a.rgba.size(); i += 4) {
        bool differs = false;
        for (int c = 0; c < 4; ++c) {
            const int e = std::abs(int(a.rgba[i + static_cast<std::size_t>(c)]) - int(b.rgba[i + static_cast<std::size_t>(c)]));
            sum += e;
            d.maximum = (std::max)(d.maximum, e);
            differs = differs || e;
            if (c < 3) d.image.rgba[i + static_cast<std::size_t>(c)] = static_cast<std::uint8_t>(e);
        }
        d.image.rgba[i + 3] = 255;
        if (differs) ++d.pixels;
    }
    d.mean = a.rgba.empty() ? 0 : sum / static_cast<double>(a.rgba.size());
    return d;
}

Raster drawRectangle(const Raster& r, std::int32_t x, std::int32_t y, std::int32_t width, std::int32_t height, std::uint32_t argb, bool filled,
                     std::int32_t thickness)
{
    Raster out = r;
    if (width <= 0 || height <= 0) return out;
    const std::uint8_t c[4] = {static_cast<std::uint8_t>(argb >> 16), static_cast<std::uint8_t>(argb >> 8), static_cast<std::uint8_t>(argb),
                               static_cast<std::uint8_t>(argb >> 24)};
    const std::int64_t t = (std::max)(1, thickness);
    for (std::int64_t yy = std::max<std::int64_t>(0, y); yy < std::min<std::int64_t>(r.height, std::int64_t(y) + height); ++yy)
        for (std::int64_t xx = std::max<std::int64_t>(0, x); xx < std::min<std::int64_t>(r.width, std::int64_t(x) + width); ++xx) {
            const bool border = xx < x + t || xx >= std::int64_t(x) + width - t || yy < y + t || yy >= std::int64_t(y) + height - t;
            if (filled || border) blend(&out.rgba[(static_cast<std::size_t>(yy) * static_cast<std::size_t>(r.width) + static_cast<std::size_t>(xx)) * 4], c);
        }
    return out;
}

Raster drawLine(const Raster& r, std::int32_t x0, std::int32_t y0, std::int32_t x1, std::int32_t y1, std::uint32_t argb, std::int32_t thickness)
{
    Raster out = r;
    const std::uint8_t c[4] = {static_cast<std::uint8_t>(argb >> 16), static_cast<std::uint8_t>(argb >> 8), static_cast<std::uint8_t>(argb),
                               static_cast<std::uint8_t>(argb >> 24)};
    const int t = (std::max)(1, (std::min)(thickness, 1000));
    // Chaque pixel touché une fois : un masque des pixels de la ligne épaissie.
    std::vector<std::uint8_t> mask(pixelCount(r), 0);
    auto dot = [&](std::int64_t cx, std::int64_t cy) {
        const int lo = -(t - 1) / 2, hi = t / 2;
        for (int dy = lo; dy <= hi; ++dy)
            for (int dx = lo; dx <= hi; ++dx) {
                const std::int64_t px = cx + dx, py = cy + dy;
                if (px >= 0 && py >= 0 && px < r.width && py < r.height) mask[static_cast<std::size_t>(py) * static_cast<std::size_t>(r.width) + static_cast<std::size_t>(px)] = 1;
            }
    };
    std::int64_t x = x0, y = y0;
    const std::int64_t dx = std::abs(std::int64_t(x1) - x0), dy = -std::abs(std::int64_t(y1) - y0);
    const int sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1;
    std::int64_t err = dx + dy;
    for (std::int64_t steps = 0; steps < 4 * 65536 + 4; ++steps) {
        dot(x, y);
        if (x == x1 && y == y1) break;
        const std::int64_t e2 = 2 * err;
        if (e2 >= dy) {
            err += dy;
            x += sx;
        }
        if (e2 <= dx) {
            err += dx;
            y += sy;
        }
    }
    for (std::size_t i = 0; i < mask.size(); ++i)
        if (mask[i]) blend(&out.rgba[4 * i], c);
    return out;
}

}  // namespace fl::img
