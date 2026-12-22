#pragma once
#include <cstdint>
#include <string>
#include <string_view>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#else
#include <arpa/inet.h>
#include <cerrno>
#include <fcntl.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>
#endif

#include <algorithm>
#include <charconv>
#include <chrono>
#include <cstdio>
#include <stdexcept>

namespace orbit::loopback {
using namespace std::chrono_literals;
using Clock = std::chrono::steady_clock;
using Deadline = Clock::time_point;
using Bytes = std::string_view;

#ifdef _WIN32
using Handle = SOCKET;
using Length = int;
constexpr Handle invalid = INVALID_SOCKET;
constexpr int writeSide = SD_SEND;
inline int lastError() { return WSAGetLastError(); }
inline bool interrupted(int error) { return error == WSAEINTR; }
inline bool pending(int error) { return error == WSAEWOULDBLOCK || error == WSAEINPROGRESS; }
inline bool unavailable(int error) {
    return error == WSAEAFNOSUPPORT || error == WSAEADDRNOTAVAIL || error == WSAEPROTONOSUPPORT
        || error == WSAENETUNREACH || error == WSAEHOSTUNREACH || error == WSAEACCES;
}
#else
using Handle = int;
using Length = socklen_t;
constexpr Handle invalid = -1;
constexpr int writeSide = SHUT_WR;
inline int lastError() { return errno; }
inline bool interrupted(int error) { return error == EINTR; }
inline bool pending(int error) { return error == EAGAIN || error == EWOULDBLOCK || error == EINPROGRESS; }
inline bool unavailable(int error) {
    return error == EAFNOSUPPORT || error == EADDRNOTAVAIL || error == EPROTONOSUPPORT
        || error == ENETUNREACH || error == EHOSTUNREACH || error == EACCES || error == EPERM;
}
#endif

struct NetworkError : std::runtime_error {
    int code;
    NetworkError(const char* operation, int error = lastError())
        : std::runtime_error(std::string(operation) + " socket error " + std::to_string(error)), code(error) {}
};
struct Timeout : std::runtime_error { Timeout() : std::runtime_error("Socket deadline expired") {} };
struct Truncated : std::runtime_error { Truncated() : std::runtime_error("Incomplete response") {} };

inline void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

struct Address {
    sockaddr_storage storage{};
    Length length = sizeof(storage);
    sockaddr* data() { return reinterpret_cast<sockaddr*>(&storage); }
    int family() const { return storage.ss_family; }

    explicit Address(int family = AF_INET, std::uint16_t port = 0) {
        if (family == AF_INET6) {
            auto& address = *reinterpret_cast<sockaddr_in6*>(&storage);
            address.sin6_family = AF_INET6;
            address.sin6_addr = in6addr_loopback;
            length = sizeof(address);
        } else {
            auto& address = *reinterpret_cast<sockaddr_in*>(&storage);
            address.sin_family = AF_INET;
            address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
            address.sin_port = htons(port);
            length = sizeof(address);
        }
    }

    std::uint16_t loopbackPort() const {
        if (family() == AF_INET6) {
            const auto& a = *reinterpret_cast<const sockaddr_in6*>(&storage);
            require(IN6_IS_ADDR_LOOPBACK(&a.sin6_addr), "Expected ::1");
            return ntohs(a.sin6_port);
        }
        const auto& a = *reinterpret_cast<const sockaddr_in*>(&storage);
        require(family() == AF_INET && a.sin_addr.s_addr == htonl(INADDR_LOOPBACK), "Expected 127.0.0.1");
        return ntohs(a.sin_port);
    }
};

struct Socket {
    Handle fd;
    Deadline deadline;

    Socket(const Socket&) = delete;
    Socket& operator=(const Socket&) = delete;
    Socket(Handle handle, Deadline end) : fd(handle), deadline(end) {
        if (fd == invalid) throw NetworkError("Open");
        try {
#ifdef _WIN32
            u_long enabled = 1;
            if (ioctlsocket(fd, FIONBIO, &enabled)) throw NetworkError("Nonblocking");
#else
            if (fcntl(fd, F_SETFL, O_NONBLOCK) < 0) throw NetworkError("Nonblocking");
#ifdef SO_NOSIGPIPE
            int enabled = 1;
            if (setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &enabled, sizeof(enabled))) throw NetworkError("NoSIGPIPE");
#endif
#endif
        } catch (...) {
            closeSocket();
            throw;
        }
    }

    static Handle open(int family, int type) {
#ifdef _WIN32
        // Every networking worker shares the process Winsock session. An
        // individual check can finish while another worker still owns sockets.
        struct Winsock {
            Winsock() {
                WSADATA data{};
                if (WSAStartup(MAKEWORD(2, 2), &data))
                    throw std::runtime_error("Winsock startup failed");
            }
            ~Winsock() { WSACleanup(); }
        };
        static const Winsock session;
#endif
        return socket(family, type, 0);
    }

    Socket(int family, int type, Deadline end) : Socket(open(family, type), end) {}
    ~Socket() { closeSocket(); }

    void closeSocket() const {
#ifdef _WIN32
        closesocket(fd);
#else
        close(fd);
#endif
    }

    Address local(int family) const {
        Address address(family);
        if (getsockname(fd, address.data(), &address.length)) throw NetworkError("Local endpoint");
        require(address.loopbackPort() != 0, "Missing ephemeral port");
        return address;
    }

    Address bindLocal(int family) const {
        Address address(family);
        if (bind(fd, address.data(), address.length)) throw NetworkError("Bind loopback");
        return local(family);
    }

    void wait(bool writing) const {
        for (;;) {
            auto remaining = std::chrono::ceil<std::chrono::milliseconds>(deadline - Clock::now());
            if (remaining <= 0ms) throw Timeout();
            const auto events = static_cast<short>(writing ? POLLOUT : POLLIN);
#ifdef _WIN32
            WSAPOLLFD item{fd, events, 0};
            int n = WSAPoll(&item, 1, static_cast<int>(remaining.count()));
#else
            pollfd item{fd, events, 0};
            int n = poll(&item, 1, static_cast<int>(remaining.count()));
#endif
            if (n > 0) return; // Let the socket operation distinguish data, EOF and errors.
            if (n < 0 && !interrupted(lastError())) throw NetworkError("Poll");
        }
    }

    void connectTo(Address address) const {
        if (connect(fd, address.data(), address.length) == 0) return;
        int error = lastError();
        if (!pending(error) && !interrupted(error)) throw NetworkError("Connect", error);
        wait(true);
        Length size = sizeof(error);
        if (getsockopt(fd, SOL_SOCKET, SO_ERROR, reinterpret_cast<char*>(&error), &size)) throw NetworkError("Connect status");
        if (error) throw NetworkError("Connect", error);
    }

    void finish() const {
        if (shutdown(fd, writeSide) == 0) return;
        const int error = lastError();
#ifdef _WIN32
        // Preserve the original error before either diagnostic changes it.
        Address peer;
        const int peerError = getpeername(fd, peer.data(), &peer.length) == 0 ? 0 : lastError();
        int pendingError = 0;
        Length size = sizeof(pendingError);
        const int queryError = getsockopt(fd, SOL_SOCKET, SO_ERROR,
            reinterpret_cast<char*>(&pendingError), &size) == 0 ? 0 : lastError();
        const auto detail = "Half-close (getpeername=" + std::to_string(peerError)
            + ", getsockopt=" + std::to_string(queryError)
            + ", SO_ERROR=" + (queryError ? std::string("unknown") : std::to_string(pendingError)) + ")";
        throw NetworkError(detail.c_str(), error);
#else
        throw NetworkError("Half-close", error);
#endif
    }

    void sendAll(Bytes bytes) const {
        while (!bytes.empty()) {
            wait(true);
#ifdef MSG_NOSIGNAL
            constexpr int flags = MSG_NOSIGNAL;
#else
            constexpr int flags = 0;
#endif
            auto n = send(fd, bytes.data(), static_cast<int>(bytes.size()), flags);
            if (n < 0 && (interrupted(lastError()) || pending(lastError()))) continue;
            if (n <= 0) throw NetworkError("Send");
            bytes.remove_prefix(static_cast<std::size_t>(n));
        }
    }

    // Cap reads independently of packet boundaries, including the two-byte frame prefix.
    std::string read(std::size_t size) const {
        std::string data(size, '\0');
        std::size_t offset = 0;
        while (offset < size) {
            if (Clock::now() >= deadline) throw Timeout();
            auto n = recv(fd, data.data() + offset, static_cast<int>(std::min<std::size_t>(2, size - offset)), 0);
            if (n < 0 && (interrupted(lastError()) || pending(lastError()))) {
                wait(false);
                continue;
            }
            if (n < 0) throw NetworkError("Receive");
            if (!n) throw Truncated();
            offset += static_cast<std::size_t>(n);
        }
        return data;
    }
};

// Both endpoints are nonblocking. Each case shares one deadline across all exchanges.
struct Pair {
    Socket client;
    Socket server;

    Handle openPeer(int family, Deadline end) {
        Socket listener(family, SOCK_STREAM, end);
        auto target = listener.bindLocal(family);
        if (listen(listener.fd, 1)) throw NetworkError("Listen");
        client.connectTo(target);
        listener.wait(false);
        return accept(listener.fd, nullptr, nullptr);
    }

    Pair(int family, Deadline end) : client(family, SOCK_STREAM, end), server(openPeer(family, end), end) {
        Address peer(family);
        if (getpeername(server.fd, peer.data(), &peer.length)) throw NetworkError("Peer endpoint");
        require(peer.family() == family && peer.loopbackPort() == client.local(family).loopbackPort(),
                "TCP peer mismatch");
    }
};

inline std::string line(const Socket& socket) {
    std::string result;
    while (result.size() < 128) {
        auto c = socket.read(1)[0];
        if (c == '\r') {
            require(socket.read(1) == "\n", "Invalid HTTP delimiter");
            return result;
        }
        result.push_back(c);
    }
    throw std::runtime_error("HTTP line too long");
}

inline unsigned length(Bytes input, int base) {
    unsigned size = 0;
    const auto end = input.data() + input.size();
    auto parsed = std::from_chars(input.data(), end, size, base);
    require(parsed.ec == std::errc{} && parsed.ptr == end && size <= 64, "Invalid HTTP size");
    return size;
}
}
