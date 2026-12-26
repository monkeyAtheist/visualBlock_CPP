// mesure.c — la bibliothèque d'essai des bibliothèques (0.49) : tests/test_dll.py et tests/test_dll_transport.py la
// compilent en bibliothèque partagée (gcc -shared -fPIC), et un projet la déclare dans son dossier dll/.
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
#include <errno.h>
#include "mesure.h"
int add(int a, int b) { return a + b; }
double mean(const double* v, int n) { double s = 0; for (int i = 0; i < n; ++i) s += v[i]; return n ? s / n : 0; }
int fill(double* out, int n) { for (int i = 0; i < n; ++i) out[i] = i * 1.5; return n; }
int get_text(char* buf, unsigned int bufferSize) { const char* t = "Bonjour \xc3\xa9t\xc3\xa9"; strncpy(buf, t, bufferSize); if (bufferSize) buf[bufferSize - 1] = 0; return (int)strlen(t); }
size_t text_len(const char* s) { return strlen(s); }
int move(Point* p, int dx) { p->x += dx; p->y *= 2; strcat(p->name, "!"); p->data[0]++; return p->x; }
Point make_point(int x, double y) { Point p; memset(&p, 0, sizeof p); p.x = x; p.y = y; strcpy(p.name, "pt"); p.data[1] = 7; return p; }
void* open_ctx(int v) { int* c = malloc(sizeof(int)); *c = v; return c; }
int ctx_value(void* c) { return *(int*)c; }
void close_ctx(void* c) { free(c); }
int divide(int a, int b, int* q, int* r) { if (!b) return -1; *q = a / b; *r = a % b; return 0; }
const char* version(void) { return "mesure 1.2"; }
BOOL is_even(int v) { return v % 2 == 0; }
size_t wlen(const wchar_t* s) { return wcslen(s); }
int bytes_sum(const void* data, int count) { const unsigned char* d = data; int s = 0; for (int i = 0; i < count; ++i) s += d[i]; return s; }
int mode_value(Mode m) { return (int)m * 10; }
Mode next_mode(Mode m) { return m == MODE_A ? MODE_B : MODE_C; }
int packed_size(void) { return (int)sizeof(Packed); }
int packed_sum(Packed p) { return p.a + (int)p.b; }
int printf_like(const char* fmt, ...) { return fmt ? (int)strlen(fmt) : 0; }
int ghost_missing_in_header(void) { return 1; }
int fails_zero(int v) { if (v == 0) { errno = ENOENT; return 0; } return v; }
void* null_or(int v) { static int x; if (!v) { errno = EACCES; return NULL; } return &x; }
int scale(const double* in, double* out, int count, double k) { for (int i = 0; i < count; ++i) out[i] = in[i] * k; return count; }
size_t to_upper(char* text, size_t textSize) { size_t n = 0; for (; n < textSize && text[n]; ++n) if (text[n] >= 'a' && text[n] <= 'z') text[n] -= 32; return n; }
int sum_points(const Point* points, int count) { int s = 0; for (int i = 0; i < count; ++i) s += points[i].x; return s; }
int fill_points(Point* points, int count) { for (int i = 0; i < count; ++i) { memset(&points[i], 0, sizeof(Point)); points[i].x = i + 1; points[i].y = 0.5 * i; strcpy(points[i].name, "p"); } return count; }
int wide_name(wchar_t* buffer, int cch) { const wchar_t* t = L"\u00e9t\u00e9 \u2713"; wcsncpy(buffer, t, (size_t)cch); if (cch > 0) buffer[cch - 1] = 0; return (int)wcslen(t); }
int handle_out(void** out) { static int z = 9; *out = &z; return 0; }
int read_handle(void* h) { return *(int*)h; }
int set_flag(BOOL* flag) { int old = *flag; *flag = !*flag; return old; }
int callback_user(int (*cb)(int), int v) { return cb ? cb(v) : -v; }
