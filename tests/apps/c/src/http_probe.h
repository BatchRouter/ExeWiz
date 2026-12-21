#ifndef EWIZ_HTTP_PROBE_H
#define EWIZ_HTTP_PROBE_H

#include <stdio.h>
#include <string.h>
#ifdef _WIN32
#include <winsock2.h>
#pragma comment(lib, "Ws2_32.lib")
#else
#include <arpa/inet.h>
#include <sys/socket.h>
#include <unistd.h>
typedef int SOCKET;
#define INVALID_SOCKET (-1)
#define closesocket close
#endif

// Only the lab's fixed loopback exchange is accepted. The host enforces the deadline.
static int http_probe(int port) {
    static const char request[] = "GET /probe HTTP/1.0\r\n\r\n";
    static const char header[] = "HTTP/1.0 200 OK\r\nContent-Length: 8\r\n\r\n";
    char response[sizeof(header) + 8]; // one extra byte to detect trailing data
    int result = 2, sent = 0, used = 0;
    struct sockaddr_in addr = {0};
#ifdef _WIN32
    WSADATA data;
    if (WSAStartup(MAKEWORD(2, 2), &data)) return 2;
#endif
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = htons((unsigned short)port);
    SOCKET sock = socket(AF_INET, SOCK_STREAM, 0);
    if (sock == INVALID_SOCKET) goto done;
    if (connect(sock, (struct sockaddr *)&addr, sizeof(addr))) goto done;
    while (sent < (int)sizeof(request) - 1) {
        int n = (int)send(sock, request + sent, (int)sizeof(request) - 1 - sent, 0);
        if (n <= 0) goto done;
        sent += n;
    }
    while (used < (int)sizeof(response)) {
        int n = (int)recv(sock, response + used, (int)sizeof(response) - used, 0);
        if (n < 0) goto done;
        if (!n) break;
        used += n;
    }
    if (used == sizeof(header) - 1 + 8 && !memcmp(response, header, sizeof(header) - 1))
        result = fwrite(response + sizeof(header) - 1, 1, 8, stdout) == 8 ? 0 : 2;
done:
    if (sock != INVALID_SOCKET) closesocket(sock);
#ifdef _WIN32
    WSACleanup();
#endif
    return result;
}
#endif
