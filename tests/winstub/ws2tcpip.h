// En-tête factice (voir windows.h dans ce dossier).
#pragma once
#include "winsock2.h"

// La liaison des instruments (0.30) : la résolution des noms. socklen_t vaut int sous Windows ; la glibc
// a pu déjà déclarer le sien (non signé), que l'on garde alors.
#include <cstddef>
#ifndef __socklen_t_defined
typedef int socklen_t;
#define __socklen_t_defined 1
#endif
struct addrinfo {
    int ai_flags, ai_family, ai_socktype, ai_protocol;
    std::size_t ai_addrlen;
    char* ai_canonname;
    struct sockaddr* ai_addr;
    struct addrinfo* ai_next;
};
int getaddrinfo(const char*, const char*, const struct addrinfo*, struct addrinfo**);
void freeaddrinfo(struct addrinfo*);
int getsockopt(SOCKET, int, int, char*, socklen_t*);

// La liaison générique (0.35) : adresses en chiffres, les deux bouts d'une connexion.
#define NI_MAXHOST 1025
#define NI_MAXSERV 32
#define NI_NUMERICHOST 0x02
#define NI_NUMERICSERV 0x08
#define AI_PASSIVE 0x01
#define AI_NUMERICHOST 0x04
int getnameinfo(const struct sockaddr*, socklen_t, char*, DWORD, char*, DWORD, int);
int getsockname(SOCKET, struct sockaddr*, socklen_t*);
int getpeername(SOCKET, struct sockaddr*, socklen_t*);
int recvfrom(SOCKET, char*, int, int, struct sockaddr*, socklen_t*);
