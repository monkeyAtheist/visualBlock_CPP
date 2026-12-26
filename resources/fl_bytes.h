// fl_bytes.h — les octets dans les programmes générés par Filaire (0.35).
//
// Une chaîne contient des octets, tels quels : ce qu'une liaison reçoit, ce qu'un instrument renvoie en
// bloc binaire, le contenu d'un fichier. Les fonctions de fl_text.h y comptent des caractères (« é » en
// est un, sur deux octets) ; celles-ci y comptent des octets, les découpent, les écrivent en hexadécimal,
// en font des nombres et des sommes de contrôle. La première position est 0.
#pragma once

#include <cmath>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>

#include "fl_runtime.h"

namespace flrt {

// « Extraire des octets » : count octets à partir de l'octet start ; jusqu'au bout si count est négatif.
// Un début négatif vaut 0 ; au-delà de la fin, rien.
inline std::string bytes_slice(const std::string& bytes, int32_t start, int32_t count)
{
    const std::size_t from = start < 0 ? 0 : static_cast<std::size_t>(start);
    if (from >= bytes.size() || count == 0) return std::string();
    return bytes.substr(from, count < 0 ? std::string::npos : static_cast<std::size_t>(count));
}

// « Octet » : la valeur de l'octet à cette position, de 0 à 255 ; -1 s'il n'y en a pas.
inline int32_t bytes_at(const std::string& bytes, int32_t index)
{
    if (index < 0 || static_cast<std::size_t>(index) >= bytes.size()) return -1;
    return static_cast<int32_t>(static_cast<unsigned char>(bytes[static_cast<std::size_t>(index)]));
}

// « Octets en hexadécimal » : deux chiffres par octet, séparés par separator : « 01 A2 FF ».
inline std::string bytes_to_hex(const std::string& bytes, const std::string& separator, bool upper)
{
    const char* const digits = upper ? "0123456789ABCDEF" : "0123456789abcdef";
    std::string out;
    out.reserve(bytes.size() * (2 + separator.size()));
    for (std::size_t k = 0; k < bytes.size(); ++k) {
        if (k > 0) out += separator;
        const auto byte = static_cast<unsigned char>(bytes[k]);
        out += digits[byte >> 4];
        out += digits[byte & 15];
    }
    return out;
}

// « Hexadécimal en octets » : « 01 A2 FF », « 01a2ff », « 0x01, 0xA2, 0xFF », « 01:A2:FF »… Les chiffres
// vont par deux ; un chiffre seul entre deux séparateurs est un octet (« 1 A2 3 » : 01 A2 03). Séparateurs :
// espaces, fins de ligne, virgules, points-virgules, deux-points, tirets, traits de soulignement.
inline std::string bytes_from_hex(const std::string& text, const char* where)
{
    const auto value = [](char c) -> int {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        return -1;
    };
    std::string out;
    std::size_t i = 0;
    while (i < text.size()) {
        const char c = text[i];
        if (c == ' ' || c == '\t' || c == '\r' || c == '\n' || c == ',' || c == ';' || c == ':' || c == '-' || c == '_') {
            ++i;
            continue;
        }
        if (c == '0' && i + 1 < text.size() && (text[i + 1] == 'x' || text[i + 1] == 'X')) i += 2;
        std::size_t end = i;
        while (end < text.size() && value(text[end]) >= 0) ++end;
        const std::size_t count = end - i;
        if (count == 0) {
            // « 0x » sans chiffre à la fin du texte, ou un caractère qui n'a rien à faire là : lequel, et le
            // combientième du texte (un caractère accentué en est un seul, sur plusieurs octets).
            if (i >= text.size()) throw Error(kBadValue, "hexadécimal illisible : « 0x » sans chiffre, à la fin du texte", where ? where : "");
            std::size_t after = i;
            next_char(text, after);
            std::size_t position = 1;
            for (std::size_t k = 0; k < i; ++k)
                if ((static_cast<unsigned char>(text[k]) & 0xC0) != 0x80) ++position;
            throw Error(kBadValue,
                        "hexadécimal illisible : caractère inattendu « " + text.substr(i, after - i) + " », le " + std::to_string(position) +
                            (position == 1 ? "er" : "e") + " du texte",
                        where ? where : "");
        }
        if (count == 1) {
            out += static_cast<char>(value(text[i]));
        } else if (count % 2 == 0) {
            for (std::size_t k = i; k < end; k += 2) out += static_cast<char>(value(text[k]) * 16 + value(text[k + 1]));
        } else {
            throw Error(kBadValue, "hexadécimal illisible : « " + text.substr(i, count) + " » a un nombre impair de chiffres", where ? where : "");
        }
        i = end;
    }
    return out;
}

namespace bytes_detail {

struct Format {
    std::size_t width = 0;
    bool floating = false;
    bool is_signed = false;
};

inline Format format_of(const std::string& format, const char* where)
{
    Format f;
    if (format == "i8" || format == "u8") f.width = 1;
    else if (format == "i16" || format == "u16") f.width = 2;
    else if (format == "i32" || format == "u32" || format == "f32") f.width = 4;
    else if (format == "f64") f.width = 8;
    else throw Error(kBadValue, "format d'octets inconnu « " + format + " » : i8, u8, i16, u16, i32, u32, f32 ou f64", where ? where : "");
    f.floating = format[0] == 'f';
    f.is_signed = format[0] == 'i';
    return f;
}

// Les width octets de poids faible de v, dans l'ordre demandé.
inline void append(std::string& out, std::uint64_t v, std::size_t width, bool big_endian)
{
    for (std::size_t k = 0; k < width; ++k) out += static_cast<char>((v >> (8 * (big_endian ? width - 1 - k : k))) & 0xFF);
}

}  // namespace bytes_detail

// « Octets en nombres » : les octets lus comme une suite de nombres : format i8, u8, i16, u16, i32, u32
// (entiers, signés ou non), f32 ou f64 (flottants IEEE 754) ; big_endian : l'octet de poids fort en tête.
inline std::vector<double> bytes_to_numbers(const std::string& bytes, const std::string& format, bool big_endian, const char* where)
{
    const bytes_detail::Format f = bytes_detail::format_of(format, where);
    const std::size_t width = f.width;
    if (bytes.size() % width != 0)
        throw Error(kBadValue, std::to_string(bytes.size()) + " octets ne font pas un nombre entier de valeurs " + format + " (" +
                                   std::to_string(width) + " octets chacune)", where ? where : "");
    std::vector<double> numbers;
    numbers.reserve(bytes.size() / width);
    for (std::size_t i = 0; i < bytes.size(); i += width) {
        std::uint64_t v = 0;
        for (std::size_t k = 0; k < width; ++k) {
            const auto byte = static_cast<std::uint64_t>(static_cast<unsigned char>(bytes[i + k]));
            v |= byte << (8 * (big_endian ? width - 1 - k : k));
        }
        if (f.floating && width == 4) {
            const auto bits = static_cast<std::uint32_t>(v);
            float x = 0;
            std::memcpy(&x, &bits, sizeof x);
            numbers.push_back(static_cast<double>(x));
        } else if (f.floating) {
            double d = 0;
            std::memcpy(&d, &v, sizeof d);
            numbers.push_back(d);
        } else if (f.is_signed) {
            const std::uint64_t sign = std::uint64_t(1) << (8 * width - 1);   // l'extension du signe
            numbers.push_back(static_cast<double>(static_cast<std::int64_t>((v ^ sign) - sign)));
        } else {
            numbers.push_back(static_cast<double>(v));
        }
    }
    return numbers;
}

// « Nombres en octets » : l'inverse. Un entier est arrondi au plus proche ; une valeur qui ne tient pas
// dans le format (300 dans un u8, un NaN dans un entier) est une erreur, plutôt qu'un octet faux.
inline std::string bytes_from_numbers(const std::vector<double>& numbers, const std::string& format, bool big_endian, const char* where)
{
    const bytes_detail::Format f = bytes_detail::format_of(format, where);
    const std::size_t width = f.width;
    std::string out;
    out.reserve(numbers.size() * width);
    for (std::size_t i = 0; i < numbers.size(); ++i) {
        const double x = numbers[i];
        std::uint64_t v = 0;
        if (f.floating && width == 4) {
            const auto narrow = static_cast<float>(x);
            std::uint32_t bits = 0;
            std::memcpy(&bits, &narrow, sizeof bits);
            v = bits;
        } else if (f.floating) {
            std::memcpy(&v, &x, sizeof v);
        } else {
            const double r = std::nearbyint(x);
            const double span = std::ldexp(1.0, static_cast<int>(8 * width));   // 2^bits
            const double low = f.is_signed ? -span / 2 : 0.0;
            const double high = f.is_signed ? span / 2 - 1 : span - 1;
            if (!(r >= low && r <= high))   // (faux aussi pour un NaN)
                throw Error(kBadValue, "la valeur " + to_string(x) + ", à la position " + std::to_string(i) + ", ne tient pas dans un " + format +
                                           " (de " + to_string(low) + " à " + to_string(high) + ")", where ? where : "");
            v = static_cast<std::uint64_t>(static_cast<std::int64_t>(r));
        }
        bytes_detail::append(out, v, width, big_endian);
    }
    return out;
}

// « Somme de contrôle ». kind :
//   sum8          la somme des octets, sur 8 bits ;
//   xor8          le « ou exclusif » des octets (NMEA, bien des trames série) ;
//   lrc8          le complément à deux de la somme (LRC du Modbus ASCII) ;
//   crc8          CRC-8 (polynôme 0x07 : SMBus) ;
//   crc8_maxim    CRC-8 Maxim/Dallas (1-Wire) ;
//   crc16_modbus  CRC-16 du Modbus RTU (poids faible en tête dans la trame) ;
//   crc16_ccitt   CRC-16 CCITT « FALSE » (polynôme 0x1021, départ 0xFFFF) ;
//   crc16_xmodem  CRC-16 XMODEM (polynôme 0x1021, départ 0) ;
//   crc32         CRC-32 (Ethernet, zip, PNG).
// Rend sa valeur ; encoded reçoit ses octets, prêts à suivre ceux de la trame, de poids fort en tête si
// big_endian.
inline double bytes_checksum(const std::string& bytes, const std::string& kind, bool big_endian, std::string& encoded, const char* where)
{
    const auto each = [&bytes](auto step) {
        for (const char c : bytes) step(static_cast<std::uint32_t>(static_cast<unsigned char>(c)));
    };
    // Un CRC calculé bit à bit, le bit de poids fort d'abord (width bits, polynôme poly).
    const auto forward = [&each](std::uint32_t poly, std::uint32_t start, int width) {
        const std::uint32_t top = std::uint32_t(1) << (width - 1);
        const std::uint32_t mask = width == 32 ? 0xFFFFFFFFu : (std::uint32_t(1) << width) - 1;
        std::uint32_t crc = start;
        each([&](std::uint32_t b) {
            crc ^= b << (width - 8);
            for (int k = 0; k < 8; ++k) crc = (crc & top) ? ((crc << 1) ^ poly) & mask : (crc << 1) & mask;
        });
        return crc;
    };
    // De même, le bit de poids faible d'abord (polynôme retourné).
    const auto reflected = [&each](std::uint32_t poly, std::uint32_t start) {
        std::uint32_t crc = start;
        each([&](std::uint32_t b) {
            crc ^= b;
            for (int k = 0; k < 8; ++k) crc = (crc & 1) ? (crc >> 1) ^ poly : crc >> 1;
        });
        return crc;
    };
    std::uint32_t value = 0;
    std::size_t width = 1;
    if (kind == "sum8" || kind == "lrc8") {
        each([&](std::uint32_t b) { value = (value + b) & 0xFF; });
        if (kind == "lrc8") value = (0x100 - value) & 0xFF;
    } else if (kind == "xor8") {
        each([&](std::uint32_t b) { value ^= b; });
    } else if (kind == "crc8") {
        value = forward(0x07, 0, 8);
    } else if (kind == "crc8_maxim") {
        value = reflected(0x8C, 0);
    } else if (kind == "crc16_modbus") {
        value = reflected(0xA001, 0xFFFF);
        width = 2;
    } else if (kind == "crc16_ccitt") {
        value = forward(0x1021, 0xFFFF, 16);
        width = 2;
    } else if (kind == "crc16_xmodem") {
        value = forward(0x1021, 0, 16);
        width = 2;
    } else if (kind == "crc32") {
        value = reflected(0xEDB88320u, 0xFFFFFFFFu) ^ 0xFFFFFFFFu;
        width = 4;
    } else {
        throw Error(kBadValue, "somme de contrôle inconnue « " + kind + " » : sum8, xor8, lrc8, crc8, crc8_maxim, crc16_modbus, crc16_ccitt, crc16_xmodem ou crc32",
                    where ? where : "");
    }
    encoded.clear();
    bytes_detail::append(encoded, value, width, big_endian);
    return static_cast<double>(value);
}

}  // namespace flrt
