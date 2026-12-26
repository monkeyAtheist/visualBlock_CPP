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

// La liaison des instruments (0.30) : sockets qui ne bloquent pas, et leurs erreurs.
typedef unsigned long u_long;
#define FIONBIO 0x8004667E
#define WSAEINTR 10004
#define WSAEWOULDBLOCK 10035
#define WSAEINPROGRESS 10036
#define SO_ERROR 0x1007
#define IPPROTO_TCP 6
#define TCP_NODELAY 0x0001
#define AF_UNSPEC 0
int WSAGetLastError();
int ioctlsocket(SOCKET, long, u_long*);

// La liaison générique (0.35) : écoute, UDP, groupes de diffusion, les deux bouts d'une connexion.
#define WSAEACCES 10013
#define WSAEMSGSIZE 10040
#define WSAEADDRINUSE 10048
#define WSAEADDRNOTAVAIL 10049
#define WSAECONNABORTED 10053
#define WSAECONNRESET 10054
#define WSAESHUTDOWN 10058
#define WSAECONNREFUSED 10061
#define FIONREAD 0x4004667F
#define SOCK_DGRAM 2
#define AF_INET6 23
#define IPPROTO_IP 0
#define IPPROTO_UDP 17
#define INADDR_ANY 0x00000000
#define SO_REUSEADDR 0x0004
#define SO_BROADCAST 0x0020
#define IP_MULTICAST_IF 9
#define IP_MULTICAST_TTL 10
#define IP_ADD_MEMBERSHIP 12
#define IP_DROP_MEMBERSHIP 13
struct sockaddr_storage { short ss_family; char pad[126]; };
struct sockaddr_in6 { short sin6_family; unsigned short sin6_port; unsigned long sin6_flowinfo; unsigned char sin6_addr[16]; unsigned long sin6_scope_id; };
struct ip_mreq { struct in_addr imr_multiaddr, imr_interface; };
unsigned short ntohs(unsigned short);
unsigned long ntohl(unsigned long);
int sendto(SOCKET, const char*, int, int, const struct sockaddr*, int);

// L'attente sur plusieurs connexions (0.36).
struct WSAPOLLFD { SOCKET fd; short events; short revents; };
#ifndef POLLRDNORM
#define POLLRDNORM 0x0100
#endif
int WSAPoll(WSAPOLLFD*, ULONG, int);
