// Banc des nombres (0.39) : ce que la bibliothèque d'exécution calcule sur chaque type d'entier, de 8 à 64 bits,
// signé ou non. Une ligne par type et par fonction, les résultats à la suite : tests/test_nombres.py refait
// les mêmes calculs en Python, sur des entiers sans limite, et compare. Compilé sans le moindre avertissement
// (-Wall -Wextra -Wpedantic -Wshadow -Wconversion -Werror), par g++ et par clang++.
#define FLRT_MAIN
#include "fl_runtime.h"

#include <cinttypes>
#include <cstdio>
#include <string>
#include <vector>

namespace {

const int32_t kShifts[] = {-200, -65, -64, -63, -33, -32, -31, -17, -16, -9, -8, -7, -1, 0, 1, 7, 8, 9, 15, 16, 17, 31, 32, 33, 63, 64, 65, 200};
const double kDoubles[] = {0.5,   1.5,   2.5,     -0.5,    -1.5,       -2.5,         300.7,        -300.7, 1e10,
                           -1e10, 1e19,  -1e19,   1.8e19,  2e19,       9.3e18,       -9.3e18,      127.5,  128.5,
                           255.5, 256.5, 32767.5, 65535.5, 65536.5,    2147483647.5, 4294967295.5, 0.0,    -0.0,
                           1e300, -1e300};
const float kFloats[] = {0.5f, 1.5f, 2.5f, -2.5f, 300.75f, -300.75f, 1e10f, -1e10f, 3e19f, -3e19f, 127.5f, 255.5f, 65535.5f};
const long long kWide[] = {0, 1, -1, 127, 128, 255, 256, -128, -129, 32767, 32768, 65535, 65536, 2147483647LL, 2147483648LL, -2147483648LL,
                           4294967295LL, 4294967296LL, 9223372036854775807LL, -9223372036854775807LL - 1};
const char* const kTexts[] = {"0", "1", "-1", "127", "128", "255", "256", "-128", "-129", "65535", "65536", "0xFF", "0x100", "0xFFFF", "0x1_0000",
                              "0xFFFFFFFF", "0x1_0000_0000", "0xFFFF_FFFF_FFFF_FFFF", "0x1_0000_0000_0000_0000", "-0x80", "+0x7F", "0b1111_1111",
                              "0b1_0000_0000", " 42 ", "4_2", "42_", "", "-", "0x", "1.5", "18446744073709551615", "18446744073709551616",
                              "9223372036854775807", "9223372036854775808", "-9223372036854775808", "-9223372036854775809"};

template <typename T>
std::string text(T x) { return flrt::to_string(x); }
std::string text(bool x) { return x ? "1" : "0"; }

template <typename T>
std::vector<T> samples()
{
    std::vector<T> v{T(0), T(1), T(2), T(3), T(7), T(100), (std::numeric_limits<T>::max)(), (std::numeric_limits<T>::min)(),
                     static_cast<T>((std::numeric_limits<T>::max)() - 1), static_cast<T>((std::numeric_limits<T>::max)() / 3)};
    if constexpr (std::is_signed_v<T>) {
        v.push_back(T(-1));
        v.push_back(T(-2));
        v.push_back(T(-100));
        v.push_back(static_cast<T>((std::numeric_limits<T>::min)() + 1));
    }
    return v;
}

template <typename T, typename F>
void row(const char* type, const char* name, F f)
{
    std::string line = std::string(type) + " " + name + ":";
    for (const T x : samples<T>()) line += " " + f(x);
    std::puts(line.c_str());
}

template <typename T>
void integers(const char* type)
{
    for (const int32_t n : kShifts) {
        const std::string tag = "(" + std::to_string(n) + ")";
        row<T>(type, ("shl" + tag).c_str(), [n](T x) { return text(flrt::shift_left(x, n)); });
        row<T>(type, ("shr_signe" + tag).c_str(), [n](T x) { return text(flrt::shift_right(x, n, true)); });
        row<T>(type, ("shr_zeros" + tag).c_str(), [n](T x) { return text(flrt::shift_right(x, n, false)); });
        row<T>(type, ("rot" + tag).c_str(), [n](T x) { return text(flrt::rotated(x, n)); });
        row<T>(type, ("champ3" + tag).c_str(), [n](T x) { return text(flrt::bit_field(x, n, 3)); });
        row<T>(type, ("champ70" + tag).c_str(), [n](T x) { return text(flrt::bit_field(x, n, 70)); });
        row<T>(type, ("loge5" + tag).c_str(), [n](T x) { return text(flrt::with_bit_field(x, int8_t{-11}, n, 5)); });
        row<T>(type, ("loge40" + tag).c_str(), [n](T x) { return text(flrt::with_bit_field(x, uint64_t{0xF0F0F0F0F0ull}, n, 40)); });
        row<T>(type, ("bit" + tag).c_str(), [n](T x) { return text(flrt::bit_set(x, n)); });
        row<T>(type, ("mis" + tag).c_str(), [n](T x) { return text(flrt::with_bit(x, n, true)); });
        row<T>(type, ("ote" + tag).c_str(), [n](T x) { return text(flrt::with_bit(x, n, false)); });
        row<T>(type, ("bascule" + tag).c_str(), [n](T x) { return text(flrt::toggled_bit(x, n)); });
    }
    row<T>(type, "uns", [](T x) { return text(flrt::ones_count(x)); });
    row<T>(type, "signe", [](T x) { return text(flrt::sign<T>(x)); });
    row<T>(type, "hex", [](T x) { return flrt::shown_int(x, 16); });
    row<T>(type, "bin", [](T x) { return flrt::shown_int(x, 2); });
    row<T>(type, "dec", [](T x) { return flrt::shown_int(x, 10); });
    for (const T y : samples<T>()) {
        const std::string tag = "(" + text(y) + ")";
        row<T>(type, ("quotient" + tag).c_str(), [y](T x) { return text(flrt::quotient<T>(x, y)); });
        row<T>(type, ("reste" + tag).c_str(), [y](T x) { return text(flrt::remainder<T>(x, y)); });
        row<T>(type, ("borne" + tag).c_str(), [y](T x) { return text(flrt::clamped<T>(x, y, T(100))); });
    }
    std::string line = std::string(type) + " de_double:";
    for (const double d : kDoubles) line += " " + text(flrt::to<T>(d));
    line += " " + text(flrt::to<T>(std::numeric_limits<double>::quiet_NaN())) + " " + text(flrt::to<T>(std::numeric_limits<double>::infinity())) + " " +
            text(flrt::to<T>(-std::numeric_limits<double>::infinity()));
    std::puts(line.c_str());
    line = std::string(type) + " de_float:";
    for (const float d : kFloats) line += " " + text(flrt::to<T>(d));
    std::puts(line.c_str());
    line = std::string(type) + " d_entier:";
    for (const long long v : kWide) line += " " + text(flrt::to<T>(v));
    std::puts(line.c_str());
    line = std::string(type) + " lu:";
    for (const char* const t : kTexts) {
        T x = T(77);
        line += flrt::parse_int(t, x) ? " " + text(x) : std::string(" -");
    }
    std::puts(line.c_str());
    const std::vector<T> all = samples<T>();
    std::printf("%s tableau: %s somme=%s max=%d min=%d\n", type, flrt::to_string(all).c_str(), text(flrt::sum(all)).c_str(), flrt::index_of_max(all),
                flrt::index_of_min(all));
    const std::vector<double> reals{1.4, 2.5, 3.5, -7.6, 1e30};
    std::printf("%s converti: %s\n", type, flrt::to_string(flrt::converted<std::vector<T>>(reals)).c_str());
}

}  // namespace

int main(int argc, char** argv)
{
    integers<int8_t>("i8");
    integers<uint8_t>("u8");
    integers<int16_t>("i16");
    integers<uint16_t>("u16");
    integers<int32_t>("i32");
    integers<uint32_t>("u32");
    integers<int64_t>("i64");
    integers<uint64_t>("u64");

    // Le flottant simple : sept chiffres, pas le bruit du double qui le porterait.
    std::printf("f32 texte: %s %s %s %s %s\n", flrt::to_string(0.1f).c_str(), flrt::to_string(1.0f / 3.0f).c_str(), flrt::to_string(16777216.0f).c_str(),
                flrt::to_string(-2.5f).c_str(), flrt::to_string(std::vector<float>{0.1f, 2.0f}).c_str());
    // « Vers entier (I32) » de tout nombre, comme avant d'un double.
    std::printf("to_i32: %d %d %d %d %d %d\n", flrt::to_i32(2.5), flrt::to_i32(2.5f), flrt::to_i32(uint64_t{5}), flrt::to_i32(2147483648u),
                flrt::to_i32(int64_t{-1}), flrt::to_i32(uint8_t{200}));
    // Ce d'après quoi une énumération se retrouve : un entier porté à 64 bits, ou un nom.
    std::printf("enum_key: %" PRId64 " %" PRId64 " %" PRId64 " %s\n", flrt::enum_key(uint8_t{200}), flrt::enum_key(int8_t{-3}), flrt::enum_key(4000000000u),
                flrt::enum_key(std::string("Marche")).c_str());

    // La ligne de commande : chaque type se lit comme il s'écrit.
    flrt::Args args(argc, argv);
    const uint8_t voie = args.get_int<uint8_t>("voie", 3);
    const int64_t grand = args.get_int<int64_t>("grand", -5);
    const float gain = args.get_f32("gain", 1.5f);
    const std::vector<int16_t> t = args.get_int_array<int16_t>("t", {1, 2});
    const std::vector<float> g = args.get_f32_array("g", {0.5f});
    if (!args.ok()) return 2;
    flrt::show("voie", voie);
    flrt::show("grand", grand);
    flrt::show("gain", gain);
    flrt::show("t", t);
    flrt::show("g", g);
    flrt::show_based("voie", voie, 16);
    flrt::show_based("t", t, 2);
    return 0;
}
