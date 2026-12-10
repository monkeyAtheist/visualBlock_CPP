// En-tête factice (voir windows.h dans ce dossier).
#pragma once
#include "windows.h"

typedef unsigned long long SOCKET;
#define INVALID_SOCKET (static_cast<SOCKET>(~0))
#define AF_INET 2
#define SOCK_STREAM 1
#define SOL_SOCKET 0xffff
#define SO_RCVTIMEO 0x1006
#define SD_SEND 1
#define INADDR_LOOPBACK 0x7f000001
#define MAKEWORD(a, b) (static_cast<WORD>(((a) & 0xff) | (((b) & 0xff) << 8)))

struct WSADATA { WORD wVersion, wHighVersion; };
struct in_addr { unsigned long s_addr; };
struct sockaddr { unsigned short sa_family; char sa_data[14]; };
struct sockaddr_in { short sin_family; unsigned short sin_port; struct in_addr sin_addr; char sin_zero[8]; };

int WSAStartup(WORD, WSADATA*);
SOCKET socket(int, int, int);
int bind(SOCKET, const struct sockaddr*, int);
int listen(SOCKET, int);
SOCKET accept(SOCKET, struct sockaddr*, int*);
int recv(SOCKET, char*, int, int);
int send(SOCKET, const char*, int, int);
int setsockopt(SOCKET, int, int, const char*, int);
int shutdown(SOCKET, int);
int closesocket(SOCKET);
unsigned short htons(unsigned short);
// Attente d'une connexion découpée (0.13) : fd_set, timeval, FD_ZERO, FD_SET et select viennent de la
// glibc (sys/select.h, que <cstdlib> inclut), avec les mêmes noms que ceux de Winsock.
int connect(SOCKET, const struct sockaddr*, int);
unsigned long htonl(unsigned long);
