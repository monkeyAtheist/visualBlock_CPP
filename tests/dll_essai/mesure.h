/* mesure.h — l'en-tête de la bibliothèque d'essai des bibliothèques (0.49), tel qu'un fournisseur l'écrirait. */
#ifndef MESURE_H
#define MESURE_H
#include <stddef.h>
#ifdef _WIN32
#define MESURE_API __declspec(dllexport)
#else
#define MESURE_API
#endif
typedef int BOOL;
#define MESURE_VERSION 12

/** Un point mesuré. */
typedef struct tagPoint {
    int x;
    double y;
    char name[16];
    unsigned char data[4];
} Point;

typedef enum { MODE_A = 1, MODE_B = 4, MODE_C } Mode;

#pragma pack(push, 1)
typedef struct { char a; int b; } Packed;
#pragma pack(pop)

#ifdef __cplusplus
extern "C" {
#endif
/** Additionne deux entiers. */
MESURE_API int add(int a, int b);
MESURE_API double mean(const double* v, int n);
MESURE_API int fill(double out[], int n);
MESURE_API int get_text(char* buf, unsigned int bufferSize);
MESURE_API size_t text_len(const char* s);
MESURE_API int move(Point* p, int dx);
MESURE_API Point make_point(int x, double y);
MESURE_API void* open_ctx(int v);
MESURE_API int ctx_value(void* c);
MESURE_API void close_ctx(void* c);
MESURE_API int divide(int a, int b, int* q, int* r);
MESURE_API const char* version(void);
MESURE_API BOOL is_even(int v);
MESURE_API size_t wlen(const wchar_t* s);
MESURE_API int bytes_sum(const void* data, int count);
MESURE_API int mode_value(Mode m);
MESURE_API Mode next_mode(Mode m);
MESURE_API int packed_size(void);
MESURE_API int packed_sum(Packed p);
MESURE_API int printf_like(const char* fmt, ...);
MESURE_API int fails_zero(int v);
MESURE_API void* null_or(int v);
/* Multiplie chaque valeur par k. */
MESURE_API int scale(const double* in, double* out, int count, double k);
MESURE_API size_t to_upper(char* text, size_t textSize);
MESURE_API int sum_points(const Point* points, int count);
MESURE_API int fill_points(Point* points, int count);
MESURE_API int wide_name(wchar_t* buffer, int cch);
MESURE_API int handle_out(void** out);
MESURE_API int read_handle(void* h);
MESURE_API int set_flag(BOOL* flag);
MESURE_API int callback_user(int (*cb)(int), int v);
#ifdef __cplusplus
}
#endif
#endif
