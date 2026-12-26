// banc_octets.cpp — les octets (fl_bytes.h) : extraits, hexadécimal, nombres, sommes de contrôle.
//
//   g++ -std=c++17 -I resources tests/banc_octets.cpp -o banc && ./banc
#include "fl_bytes.h"

#include <cstdio>

using namespace flrt;

static int g_checks = 0;
#define VERIFIE(c)                                                 \
    do {                                                           \
        ++g_checks;                                                \
        if (!(c)) {                                                \
            std::printf("échec ligne %d : %s\n", __LINE__, #c);    \
            return 1;                                              \
        }                                                          \
    } while (0)

template <typename F>
static std::string echoue(F f, int32_t* code = nullptr)
{
    try {
        f();
    } catch (const Error& e) {
        if (code) *code = e.code;
        return e.message;
    }
    return "(rien)";
}

int main()
{
    const char* const ICI = "banc";
    const std::string b("\x00\x01\xA2\xFF\xC3\xA9", 6);   // dont « é », deux octets
    VERIFIE(bytes_at(b, 0) == 0 && bytes_at(b, 2) == 0xA2 && bytes_at(b, 3) == 255 && bytes_at(b, 6) == -1 && bytes_at(b, -1) == -1);
    VERIFIE(bytes_slice(b, 1, 2) == std::string("\x01\xA2", 2) && bytes_slice(b, 4, -1) == "\xC3\xA9" && bytes_slice(b, -3, 1) == std::string("\x00", 1));
    VERIFIE(bytes_slice(b, 6, 1).empty() && bytes_slice(b, 2, 0).empty() && bytes_slice(b, 5, 100) == "\xA9");
    // Hexadécimal.
    VERIFIE(bytes_to_hex(b, " ", true) == "00 01 A2 FF C3 A9" && bytes_to_hex(b, "", false) == "0001a2ffc3a9" && bytes_to_hex("", " ", true).empty());
    VERIFIE(bytes_to_hex(std::string("\x10\x20", 2), ":", true) == "10:20");
    VERIFIE(bytes_from_hex("00 01 A2 FF C3 A9", ICI) == b && bytes_from_hex("0001a2ffc3a9", ICI) == b);
    VERIFIE(bytes_from_hex("0x00, 0x01, 0xA2,\n0xff;0XC3:a9", ICI) == b && bytes_from_hex("", ICI).empty() && bytes_from_hex(" \t\n", ICI).empty());
    VERIFIE(bytes_from_hex("1 A2 3", ICI) == std::string("\x01\xA2\x03", 3) && bytes_from_hex("01-02_03", ICI) == std::string("\x01\x02\x03", 3));
    int32_t code = 0;
    VERIFIE(echoue([&] { bytes_from_hex("01 G2", ICI); }, &code) == "hexadécimal illisible : caractère inattendu « G », le 4e du texte" && code == kBadValue);
    VERIFIE(echoue([&] { bytes_from_hex("été", ICI); }) == "hexadécimal illisible : caractère inattendu « é », le 1er du texte");
    VERIFIE(echoue([&] { bytes_from_hex("ABC", ICI); }) == "hexadécimal illisible : « ABC » a un nombre impair de chiffres");
    VERIFIE(echoue([&] { bytes_from_hex("é1 Z", ICI); }) == "hexadécimal illisible : caractère inattendu « é », le 1er du texte");
    VERIFIE(echoue([&] { bytes_from_hex("0A,é", ICI); }) == "hexadécimal illisible : caractère inattendu « é », le 4e du texte");
    VERIFIE(echoue([&] { bytes_from_hex("été 0xZ1", ICI); }) == "hexadécimal illisible : caractère inattendu « é », le 1er du texte");
    VERIFIE(echoue([&] { bytes_from_hex("0A 0xZ1", ICI); }) == "hexadécimal illisible : caractère inattendu « Z », le 6e du texte");
    VERIFIE(echoue([&] { bytes_from_hex("12 0x", ICI); }) == "hexadécimal illisible : « 0x » sans chiffre, à la fin du texte");
    // Nombres, dans les deux sens et les deux ordres.
    const std::vector<double> n = {0, 1, -1, 127, -128};
    VERIFIE(bytes_from_numbers(n, "i8", false, ICI) == std::string("\x00\x01\xFF\x7F\x80", 5));
    VERIFIE(bytes_to_numbers(std::string("\x00\x01\xFF\x7F\x80", 5), "i8", false, ICI) == n);
    VERIFIE(bytes_from_numbers({258, 65535}, "u16", false, ICI) == std::string("\x02\x01\xFF\xFF", 4));
    VERIFIE(bytes_from_numbers({258, 65535}, "u16", true, ICI) == std::string("\x01\x02\xFF\xFF", 4));
    VERIFIE(bytes_from_numbers({-2}, "i16", true, ICI) == std::string("\xFF\xFE", 2) && bytes_from_numbers({2.5, 3.5, -0.4}, "u8", false, ICI) == std::string("\x02\x04\x00", 3));
    VERIFIE(bytes_from_numbers({4294967295.0, 305419896.0}, "u32", true, ICI) == std::string("\xFF\xFF\xFF\xFF\x12\x34\x56\x78", 8));
    VERIFIE(bytes_from_numbers({-2147483648.0}, "i32", false, ICI) == std::string("\x00\x00\x00\x80", 4));
    VERIFIE(bytes_from_numbers({1.0}, "f32", true, ICI) == std::string("\x3F\x80\x00\x00", 4) && bytes_from_numbers({1.0}, "f64", false, ICI) == std::string("\x00\x00\x00\x00\x00\x00\xF0\x3F", 8));
    for (const char* f : {"i8", "u8", "i16", "u16", "i32", "u32", "f32", "f64"})
        for (const bool big : {false, true}) {
            const std::vector<double> v = {0, 1, 100, 127};
            VERIFIE(bytes_to_numbers(bytes_from_numbers(v, f, big, ICI), f, big, ICI) == v);
        }
    VERIFIE(bytes_from_numbers({}, "u8", false, ICI).empty());
    VERIFIE(echoue([&] { bytes_from_numbers({1, 300}, "u8", false, ICI); }, &code) == "la valeur 300, à la position 1, ne tient pas dans un u8 (de 0 à 255)" && code == kBadValue);
    VERIFIE(echoue([&] { bytes_from_numbers({-1}, "u16", false, ICI); }) == "la valeur -1, à la position 0, ne tient pas dans un u16 (de 0 à 65535)");
    VERIFIE(echoue([&] { bytes_from_numbers({128}, "i8", false, ICI); }) == "la valeur 128, à la position 0, ne tient pas dans un i8 (de -128 à 127)");
    VERIFIE(echoue([&] { bytes_from_numbers({std::nan("")}, "i32", false, ICI); }).find("ne tient pas dans un i32") != std::string::npos);
    VERIFIE(echoue([&] { bytes_from_numbers({1}, "u24", false, ICI); }).find("format d'octets inconnu « u24 »") == 0);
    VERIFIE(echoue([&] { bytes_to_numbers("abc", "u16", false, ICI); }) == "3 octets ne font pas un nombre entier de valeurs u16 (2 octets chacune)");
    // Sommes de contrôle : les valeurs de référence de « 123456789 ».
    const std::string ref = "123456789";
    std::string o;
    VERIFIE(bytes_checksum(ref, "sum8", false, o, ICI) == 0xDD && o == "\xDD");
    VERIFIE(bytes_checksum(ref, "xor8", false, o, ICI) == 0x31 && o == "1");
    VERIFIE(bytes_checksum(ref, "lrc8", false, o, ICI) == 0x23 && o == "#");
    VERIFIE(bytes_checksum(ref, "crc8", false, o, ICI) == 0xF4 && o == "\xF4");
    VERIFIE(bytes_checksum(ref, "crc8_maxim", false, o, ICI) == 0xA1 && o == "\xA1");
    VERIFIE(bytes_checksum(ref, "crc16_modbus", false, o, ICI) == 0x4B37 && o == "\x37\x4B");
    VERIFIE(bytes_checksum(ref, "crc16_modbus", true, o, ICI) == 0x4B37 && o == "\x4B\x37");
    VERIFIE(bytes_checksum(ref, "crc16_ccitt", true, o, ICI) == 0x29B1 && o == "\x29\xB1");
    VERIFIE(bytes_checksum(ref, "crc16_xmodem", true, o, ICI) == 0x31C3 && o == "\x31\xC3");
    VERIFIE(bytes_checksum(ref, "crc32", false, o, ICI) == 3421780262.0 && o == "\x26\x39\xF4\xCB");
    VERIFIE(bytes_checksum(ref, "crc32", true, o, ICI) == 0xCBF43926u && o == "\xCB\xF4\x39\x26");
    // Une trame Modbus RTU connue : 01 03 00 00 00 0A, CRC C5 CD.
    VERIFIE(bytes_checksum(bytes_from_hex("01 03 00 00 00 0A", ICI), "crc16_modbus", false, o, ICI) == 0xCDC5 && bytes_to_hex(o, " ", true) == "C5 CD");
    // Une phrase NMEA : le « ou exclusif » de ce qui est entre $ et *.
    VERIFIE(bytes_checksum("GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,", "xor8", false, o, ICI) == 0x47);
    VERIFIE(bytes_checksum("", "crc32", false, o, ICI) == 0 && bytes_checksum("", "crc16_modbus", false, o, ICI) == 0xFFFF && bytes_checksum("", "sum8", false, o, ICI) == 0);
    VERIFIE(echoue([&] { bytes_checksum(ref, "md5", false, o, ICI); }, &code).find("somme de contrôle inconnue « md5 »") == 0 && code == kBadValue);
    std::printf("ok (%d vérifications)\n", g_checks);
    return 0;
}
