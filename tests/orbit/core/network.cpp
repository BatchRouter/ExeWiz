#include "network.hpp"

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

namespace orbit {
namespace {
using namespace std::chrono_literals;
using Clock = std::chrono::steady_clock;
using Deadline = Clock::time_point;
using Bytes = std::string_view;

#ifdef _WIN32
using Handle = SOCKET;
using Length = int;
constexpr Handle invalid = INVALID_SOCKET;
constexpr int writeSide = SD_SEND;
int lastError() { return WSAGetLastError(); }
bool interrupted(int error) { return error == WSAEINTR; }
bool pending(int error) { return error == WSAEWOULDBLOCK || error == WSAEINPROGRESS; }
bool unavailable(int error) {
    return error == WSAEAFNOSUPPORT || error == WSAEADDRNOTAVAIL || error == WSAEPROTONOSUPPORT
        || error == WSAENETUNREACH || error == WSAEHOSTUNREACH || error == WSAEACCES;
}
struct Runtime {
    Runtime() {
        WSADATA data{};
        if (WSAStartup(MAKEWORD(2, 2), &data)) throw std::runtime_error("Winsock startup failed");
    }
    ~Runtime() { WSACleanup(); }
};
#else
using Handle = int;
using Length = socklen_t;
constexpr Handle invalid = -1;
constexpr int writeSide = SHUT_WR;
int lastError() { return errno; }
bool interrupted(int error) { return error == EINTR; }
bool pending(int error) { return error == EAGAIN || error == EWOULDBLOCK || error == EINPROGRESS; }
bool unavailable(int error) {
    return error == EAFNOSUPPORT || error == EADDRNOTAVAIL || error == EPROTONOSUPPORT
        || error == ENETUNREACH || error == EHOSTUNREACH || error == EACCES || error == EPERM;
}
struct Runtime {};
#endif

struct NetworkError : std::runtime_error {
    int code;
    NetworkError(const char* operation, int error = lastError())
        : std::runtime_error(std::string(operation) + " socket error " + std::to_string(error)), code(error) {}
};
struct Timeout : std::runtime_error { Timeout() : std::runtime_error("Socket deadline expired") {} };
struct Truncated : std::runtime_error { Truncated() : std::runtime_error("Incomplete response") {} };

void require(bool ok, const char* message) {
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

    Socket(int family, int type, Deadline end) : Socket(socket(family, type, 0), end) {}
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
        if (shutdown(fd, writeSide)) throw NetworkError("Half-close");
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

std::string challenge(std::uint32_t seed) {
    std::string data("\0\xff", 2);
    seed ^= seed >> 24;
    for (int shift : {16, 8, 0}) data.push_back(static_cast<char>(seed >> shift));
    return data;
}

std::string readFrame(const Socket& socket) {
    auto high = static_cast<unsigned char>(socket.read(1)[0]);
    auto low = static_cast<unsigned char>(socket.read(1)[0]);
    auto length = high * 256u + low;
    require(length <= 512, "Oversized TCP frame");
    return socket.read(length);
}

void frames(Pair& pair, std::uint32_t seed) {
    auto payload = challenge(seed);
    pair.client.sendAll(Bytes("\0", 1));
    pair.client.sendAll(Bytes("\5", 1));
    pair.client.sendAll(payload.substr(0, 2));
    pair.client.sendAll(payload.substr(2));
    require(readFrame(pair.server) == payload, "Binary request mismatch");
    pair.server.sendAll(std::string("\0\2OK\0\5", 6) + payload);
    require(readFrame(pair.client) == "OK" && readFrame(pair.client) == payload, "Ordered replies mismatch");
    pair.client.sendAll(Bytes("\0\3AB", 4));
    pair.client.finish();
    try {
        readFrame(pair.server);
    } catch (const Truncated&) {
        return;
    }
    throw std::runtime_error("Accepted incomplete TCP frame");
}

void datagrams(Deadline end, std::uint32_t seed) {
    Socket client(AF_INET, SOCK_DGRAM, end), server(AF_INET, SOCK_DGRAM, end);
    auto source = client.bindLocal(AF_INET);
    auto dest = server.bindLocal(AF_INET);
    for (const auto& data : {std::string(), challenge(seed)}) {
        client.wait(true);
        const int size = static_cast<int>(data.size());
        if (sendto(client.fd, data.data(), size, 0, dest.data(), dest.length) != size) throw NetworkError("UDP send");
        server.wait(false);
        Address peer;
        char received[16];
        auto n = recvfrom(server.fd, received, sizeof(received), 0, peer.data(), &peer.length);
        if (n < 0) throw NetworkError("UDP receive");
        require(peer.loopbackPort() == source.loopbackPort(), "UDP sender mismatch");
        require(n == size && Bytes(received, size) == data, "UDP length or payload mismatch");
    }
}

constexpr Bytes get10 = "GET /probe HTTP/1.0\r\n\r\n";
constexpr Bytes get11 = "GET /probe HTTP/1.1\r\nHost: localhost\r\n\r\n";
constexpr Bytes header10 = "HTTP/1.0 200 OK\r\nContent-Length: 8\r\n\r\n";
constexpr Bytes text = "\xc3\x85\xe9\x9b\xaa"; // Å雪 in UTF-8

std::string line(const Socket& socket) {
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

unsigned length(Bytes input, int base) {
    unsigned size = 0;
    const auto end = input.data() + input.size();
    auto parsed = std::from_chars(input.data(), end, size, base);
    require(parsed.ec == std::errc{} && parsed.ptr == end && size <= 64, "Invalid HTTP size");
    return size;
}

// These local fixtures have one framing header. Fixed-length reads must not wait for EOF.
std::string http11(const Socket& client) {
    require(line(client) == "HTTP/1.1 200 OK", "HTTP status mismatch");
    auto header = line(client);
    require(line(client).empty(), "Unexpected HTTP headers");
    constexpr Bytes prefix = "Content-Length: ";
    if (header.compare(0, prefix.size(), prefix) == 0) {
        auto size = length(Bytes(header).substr(prefix.size()), 10);
        require(size == text.size(), "Content length mismatch");
        return client.read(size);
    }
    require(header == "Transfer-Encoding: chunked", "HTTP framing mismatch");
    std::string body;
    for (;;) {
        auto size = length(line(client), 16);
        require(body.size() + size <= text.size(), "Oversized HTTP body");
        body += client.read(size);
        require(line(client).empty(), "Invalid chunk delimiter");
        if (!size) return body;
    }
}

void unicodeHttp(Deadline end) {
    for (bool chunked : {false, true}) {
        for (bool truncated : {false, true}) {
            Pair pair(AF_INET, end);
            pair.client.sendAll(get11);
            require(pair.server.read(get11.size()) == get11, "HTTP/1.1 request mismatch");
            if (chunked) {
                pair.server.sendAll("HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n");
                pair.server.sendAll("2\r\n\xc3\x85\r\n3\r\n\xe9\x9b\xaa\r\n");
                if (!truncated) pair.server.sendAll("0\r\n\r\n");
            } else {
                pair.server.sendAll("HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\n");
                pair.server.sendAll(text.substr(0, truncated ? 4 : 5));
            }
            if (truncated) pair.server.finish();
            try {
                auto body = http11(pair.client);
                require(!truncated && body == text, "Unexpected HTTP/1.1 body");
            } catch (const Truncated&) {
                if (!truncated) throw;
            }
        }
    }
}

std::string readProbe(const Socket& client) {
    require(client.read(header10.size()) == header10, "Invalid HTTP/1.0 response header");
    auto body = client.read(8);
    try {
        client.read(1);
    } catch (const Truncated&) {
        return body;
    }
    throw std::runtime_error("Trailing HTTP/1.0 response bytes");
}

void splitHttp(Deadline end, std::uint32_t seed) {
    char token[9];
    std::snprintf(token, sizeof(token), "%08x", static_cast<unsigned>(seed));
    for (bool truncated : {false, true}) {
        Pair pair(AF_INET, end);
        pair.client.sendAll(get10);
        require(pair.server.read(get10.size()) == get10, "HTTP/1.0 request mismatch");
        pair.server.sendAll(header10);
        pair.server.sendAll(Bytes(token, 3));
        pair.server.sendAll(Bytes(token + 3, truncated ? 4 : 5));
        pair.server.finish();
        try {
            auto body = readProbe(pair.client);
            require(!truncated && body == token, "Unexpected HTTP/1.0 body");
        } catch (const Truncated&) {
            if (!truncated) throw;
        }
    }
}
}

std::string probeLoopback(std::uint16_t port) {
    try {
        if (!port) return {};
        [[maybe_unused]] Runtime runtime;
        Socket client(AF_INET, SOCK_STREAM, Clock::now() + 2s);
        client.connectTo(Address(AF_INET, port));
        client.sendAll(get10);
        return readProbe(client);
    } catch (...) {
        return {};
    }
}

Check checkNetwork(std::string_view id, std::uint32_t seed) {
    Check result{std::string(id), "pending", "", ""};
    if (id == "N01") result.expected = "IPv4 framed binary request, two ordered replies, reject partial frame";
    else if (id == "N02") result.expected = "HTTP 200, five UTF-8 bytes, fixed and chunked, reject both truncations";
    else if (id == "N03") result.expected = "UDP loopback sender, empty and five-byte datagrams";
    else if (id == "N04") result.expected = "Idle TCP read times out at 50 ms, then receives one byte";
    else if (id == "N05") result.expected = "IPv6 ::1 peer and framed binary round trip";
    else if (id == "N12") result.expected = "GET /probe HTTP/1.0, exact split eight-byte reply, reject seven bytes";
    else return result;

    try {
        [[maybe_unused]] Runtime runtime;
        const auto end = Clock::now() + 2s;
        if (id == "N01" || id == "N05") {
            Pair pair(id == "N05" ? AF_INET6 : AF_INET, end);
            frames(pair, seed);
            result.observed = std::string(id == "N05" ? "::1" : "127.0.0.1")
                + " peer verified, five binary bytes, ordered OK and echo, incomplete frame rejected";
        } else if (id == "N02") {
            unicodeHttp(end);
            result.observed = "HTTP/1.1 200, UTF-8 c385e99baa read before EOF, short body and missing zero chunk rejected";
        } else if (id == "N03") {
            datagrams(end, seed);
            result.observed = "Both source ports and addresses matched, 0 and 5 bytes verified";
        } else if (id == "N04") {
            Pair pair(AF_INET, end);
            const auto start = Clock::now();
            pair.client.deadline = start + 50ms;
            try {
                pair.client.read(1);
                throw std::runtime_error("Unexpected data on idle connection");
            } catch (const Timeout&) {
                const auto elapsed = std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now() - start);
                require(elapsed >= 50ms && elapsed < 2s, "Idle read duration outside limit");
                pair.client.deadline = end;
                pair.server.sendAll("!");
                require(pair.client.read(1) == "!", "Read failed after timeout");
                result.observed = "Idle read timed out after " + std::to_string(elapsed.count()) + " ms, next byte matched";
            }
        } else {
            splitHttp(end, seed);
            result.observed = "Exact GET verified, 3 + 5 bytes matched, 3 + 4 bytes rejected";
        }
        result.status = "pass";
    } catch (const NetworkError& e) {
        result.status = unavailable(e.code) ? "blocked" : "fail";
        result.observed = std::string(id == "N05" ? "IPv6 ::1: " : "") + e.what();
    } catch (const std::exception& e) {
        result.status = "fail";
        result.observed = e.what();
    } catch (...) {
        result.status = "fail";
        result.observed = "Unexpected network error";
    }
    return result;
}
}
