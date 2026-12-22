#include "network.hpp"
#include "loopback.hpp"

namespace orbit {
using namespace loopback;
namespace {
std::string challenge(std::uint32_t seed) {
    std::string data("\0\xff", 2);
    seed ^= seed >> 24;
    for (int shift : {16, 8, 0}) data.push_back(static_cast<char>(seed >> shift));
    return data;
}

unsigned frameLength(const Socket& socket) {
    auto high = static_cast<unsigned char>(socket.read(1)[0]);
    auto low = static_cast<unsigned char>(socket.read(1)[0]);
    auto length = high * 256u + low;
    require(length <= 512, "Oversized TCP frame");
    return length;
}

std::string readFrame(const Socket& socket) {
    return socket.read(frameLength(socket));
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
    // Only EOF at the missing third byte is a valid negative result. Confirm
    // delivery before shutdown and prove that the reverse stream stays usable.
    require(frameLength(pair.server) == 3 && pair.server.read(2) == "AB", "Partial frame prefix mismatch");
    pair.client.finish();
    try {
        pair.server.read(1);
    } catch (const Truncated&) {
        pair.server.sendAll(std::string("\0\3EOF", 5));
        require(readFrame(pair.client) == "EOF", "Missing reply after half-close");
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
                + " peer verified, five binary bytes, ordered OK and echo, incomplete frame rejected, reverse reply after EOF";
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
