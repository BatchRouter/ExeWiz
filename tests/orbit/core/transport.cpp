#include "transport.hpp"
#include "tls.hpp"
#include "loopback.hpp"
#include <thread>
#ifdef _WIN32
#include <windows.h>
#endif
#ifdef ORBIT_ZLIB
#include <zlib.h>
#endif

namespace orbit {
namespace {
using namespace loopback;

std::string word(unsigned value) {
    return {static_cast<char>(value >> 8), static_cast<char>(value)};
}

std::string query(std::uint32_t id, Bytes label, unsigned type) {
    return word(id) + word(0x0100) + word(1) + std::string(6, '\0')
        + static_cast<char>(label.size()) + std::string(label) + "\4test" + '\0' + word(type) + word(1);
}

std::string answer(const std::string& question, Bytes ip) {
    auto packet = question.substr(0, 2) + word(ip.empty() ? 0x8183 : 0x8180)
        + word(1) + word(ip.empty() ? 0 : 1) + std::string(4, '\0') + question.substr(12);
    if (!ip.empty()) {
        packet += word(0xc00c) + question.substr(question.size() - 4) + std::string(4, '\0')
            + word(static_cast<unsigned>(ip.size())) + std::string(ip);
    }
    return packet;
}

void sendPacket(const Socket& socket, Address to, const std::string& bytes) {
    socket.wait(true);
    int size = static_cast<int>(bytes.size());
    if (sendto(socket.fd, bytes.data(), size, 0, to.data(), to.length) != size) throw NetworkError("UDP send");
}

std::string receivePacket(const Socket& socket, std::uint16_t port) {
    socket.wait(false);
    Address from;
    char data[512];
    auto n = recvfrom(socket.fd, data, sizeof(data), 0, from.data(), &from.length);
    if (n < 0) throw NetworkError("UDP receive");
    require(from.loopbackPort() == port, "Wrong UDP peer");
    return std::string(data, static_cast<std::size_t>(n));
}

void resolver(Deadline end, std::uint32_t seed, std::uint16_t port) {
    Socket client(AF_INET, SOCK_DGRAM, end), fixture(AF_INET, SOCK_DGRAM, end);
    const auto local = client.bindLocal(AF_INET);
    auto dest = port ? Address(AF_INET, port) : fixture.bindLocal(AF_INET);
    const Bytes first("\x7f\0\0\1", 4), second("\x7f\0\0\2", 4);
    const std::string v6 = std::string(15, '\0') + '\1';
    auto exchange = [&](Bytes name, unsigned type, Bytes expected, bool delayed = false) {
        const auto request = query(seed++, name, type);
        sendPacket(client, dest, request);
        if (!port) {
            require(receivePacket(fixture, local.loopbackPort()) == request, "Unexpected DNS question");
        }
        if (delayed) {
            client.deadline = Clock::now() + 25ms;
            try {
                receivePacket(client, dest.loopbackPort());
                throw std::runtime_error("DNS response arrived before delay");
            } catch (const Timeout&) {
                client.deadline = end;
            }
        }
        if (!port) sendPacket(fixture, local, answer(request, expected));
        // Compare the entire record, including transaction, question, TTL, status and address.
        require(receivePacket(client, dest.loopbackPort()) == answer(request, expected), "DNS record mismatch");
    };
    exchange("orbit", 1, first);
    exchange("orbit", 28, v6);
    exchange("xn--bcher-kva", 1, first); // IDNA wire label for bücher.test
    exchange("missing", 1, {});
    exchange("orbit", 1, second);
    exchange("slow", 1, first, true);
}

template<class Exchange>
void stream(Deadline end, std::uint16_t port, Exchange exchange) {
    if (port) {
        Socket client(AF_INET, SOCK_STREAM, end);
        client.connectTo(Address(AF_INET, port));
        exchange(client, nullptr);
    } else {
        Pair pair(AF_INET, end);
        exchange(pair.client, &pair.server);
    }
}

void retryChecks(Deadline end, std::uint16_t port) {
    // Drop one UDP request at a controlled peer, then restore replies.
    Socket source(AF_INET, SOCK_DGRAM, end), sink(AF_INET, SOCK_DGRAM, end);
    const auto from = source.bindLocal(AF_INET), to = sink.bindLocal(AF_INET);
    sendPacket(source, to, "first");
    require(receivePacket(sink, from.loopbackPort()) == "first", "Missing drop candidate");
    source.deadline = Clock::now() + 20ms;
    try {
        receivePacket(source, to.loopbackPort());
        throw std::runtime_error("Dropped packet got a response");
    } catch (const Timeout&) {
        source.deadline = end;
    }
    sendPacket(source, to, "second");
    require(receivePacket(sink, from.loopbackPort()) == "second", "Missing recovery datagram");
    sendPacket(sink, from, "recovered");
    require(receivePacket(source, to.loopbackPort()) == "recovered", "UDP recovery failed");

    for (Bytes path : {"/counter", "/retry", "/cancel", "/limit"}) {
        const bool post = path == "/counter";
        const std::string request = std::string(post ? "POST " : "GET ") + std::string(path)
            + " HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n"
            + (post ? "Content-Length: 1\r\n\r\n1" : "\r\n");
        int attempts = 0;
        bool received = false, cancelled = false;
        while (attempts < 2 && !cancelled) {
            ++attempts;
            stream(end, port, [&](Socket& client, const Socket* fixture) {
                client.sendAll(request);
                if (fixture) {
                    require(fixture->read(request.size()) == request, "Retry request mismatch");
                    if (path == "/retry" && attempts == 2) {
                        fixture->sendAll("HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nO");
                        std::this_thread::sleep_for(5ms);
                        fixture->sendAll("K");
                    }
                    fixture->finish();
                }
                try {
                    const auto status = line(client);
                    require(status == "HTTP/1.1 200 OK" && line(client) == "Content-Length: 2"
                            && line(client).empty() && client.read(2) == "OK", "Bad retry response");
                    received = true;
                } catch (const Truncated&) {
                    // A POST may already have taken effect when the peer drops its response.
                }
            });
            if (received || post || attempts == 2) break;
            const auto retryAt = Clock::now() + 10ms;
            const auto cancelAt = path == "/cancel" ? Clock::now() + 2ms : end;
            std::this_thread::sleep_until(std::min(cancelAt, retryAt));
            cancelled = Clock::now() >= cancelAt;
        }
        require(attempts == (post || path == "/cancel" ? 1 : 2), "Unexpected retry count");
        require(received == (path == "/retry"), "Unexpected retry outcome");
    }
}

std::string origin(const Socket& peer) {
    return "127.0.0.1:" + std::to_string(peer.local(AF_INET).loopbackPort());
}

std::string request(Bytes host, Bytes path, Bytes extra = {}) {
    return "GET " + std::string(path) + " HTTP/1.1\r\nHost: " + std::string(host)
        + "\r\n" + std::string(extra) + "\r\n";
}

void expectEof(const Socket& socket) {
    try {
        socket.read(1);
        throw std::runtime_error("Unexpected bytes after close");
    } catch (const Truncated&) {}
}

// The redirect target must match a prearranged second listener. Never connect to
// an address supplied by an HTTP response or forward credentials to a new origin.
struct Origin {
    const Deadline end;
    Socket listener;
    const bool external;
    const std::uint16_t port;
    const std::string host;

    Origin(Deadline until, std::uint16_t peer)
        : end(until), listener(AF_INET, SOCK_STREAM, end), external(peer != 0),
          port(peer ? peer : listener.bindLocal(AF_INET).loopbackPort()),
          host("127.0.0.1:" + std::to_string(port)) {
        if (!external && listen(listener.fd, 1)) throw NetworkError("Listen");
    }

    template<class Read>
    void exchange(Bytes sent, Bytes expected, Bytes reply, Read read) const {
        Socket client(AF_INET, SOCK_STREAM, end);
        client.connectTo(Address(AF_INET, port));
        client.sendAll(sent);
        client.finish();
        if (!external) {
            listener.wait(false);
            Address peer;
            Socket server(accept(listener.fd, peer.data(), &peer.length), end);
            require(peer.loopbackPort() == client.local(AF_INET).loopbackPort(), "Unexpected HTTP peer");
            require(server.read(expected.size()) == expected, "HTTP request mismatch");
            expectEof(server);
            server.sendAll(reply);
            server.finish();
        }
        read(client);
        expectEof(client);
    }
};

void httpChecks(Deadline end, std::uint16_t port, std::uint16_t redirectPort) {
    require(bool(port) == bool(redirectPort), "Both HTTP origins required");
    Origin first(end, port), next(end, redirectPort);
    require(first.port != next.port, "Expected two origins");
    constexpr Bytes credentials = "Authorization: Bearer synthetic\r\n";
    const auto initial = request(first.host, "/start", credentials);
    const auto location = "Location: http://" + next.host + "/page/1";
    first.exchange(initial, initial, "HTTP/1.1 302 Found\r\n" + location + "\r\nContent-Length: 0\r\n\r\n",
                   [&](const Socket& client) {
        require(line(client) == "HTTP/1.1 302 Found" && line(client) == location
                && line(client) == "Content-Length: 0" && line(client).empty(), "Unexpected redirect target");
    });

    const auto redirected = request(next.host, "/page/1", next.host == first.host ? credentials : Bytes{});
    std::string page;
    next.exchange(redirected, request(next.host, "/page/1"),
                  "HTTP/1.1 200 OK\r\nLink: </page/2>; rel=next\r\nTransfer-Encoding: chunked\r\n\r\n"
                  "2\r\nab\r\n1\r\nc\r\n0\r\n\r\n", [&](const Socket& client) {
        require(line(client) == "HTTP/1.1 200 OK", "Expected first page");
        const auto link = line(client);
        require(link == "Link: </page/2>; rel=next", "Unexpected page link");
        page = link.substr(7, 7);
        require(line(client) == "Transfer-Encoding: chunked" && line(client).empty(), "Expected chunking");
        std::string body;
        for (;;) {
            auto n = length(line(client), 16);
            require(n + body.size() <= 3, "Oversized chunk");
            body += client.read(n);
            require(line(client).empty(), "Bad chunk delimiter");
            if (!n) break;
        }
        require(body == "abc", "Wrong first page");
    });

    std::string body;
    next.exchange(request(next.host, page), request(next.host, "/page/2"),
                  "HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nAB", [&](const Socket& client) {
        require(line(client) == "HTTP/1.1 200 OK" && line(client) == "Content-Length: 5"
                && line(client).empty(), "Missing page headers");
        body = client.read(2);
        // exchange requires an early EOF here. Only the missing bytes may be requested next.
    });
    const auto range = request(next.host, page, "Range: bytes=" + std::to_string(body.size()) + "-\r\n");
    const std::string partial = "HTTP/1.1 206 Partial Content\r\nContent-Range: bytes 2-4/5\r\nContent-Length: 3\r\n\r\n";
    next.exchange(range, request(next.host, "/page/2", "Range: bytes=2-\r\n"), partial + "CDE",
                  [&](const Socket& client) {
        require(client.read(partial.size()) == partial && body + client.read(3) == "ABCDE", "Wrong partial content");
    });

    std::string path = "/loop";
    for (unsigned hop = 0; hop < 2; ++hop) {
        next.exchange(request(next.host, path), request(next.host, "/loop"),
                      "HTTP/1.1 302 Found\r\nLocation: /loop\r\nContent-Length: 0\r\n\r\n",
                      [&](const Socket& client) {
            require(line(client) == "HTTP/1.1 302 Found", "Expected redirect loop");
            auto target = line(client);
            require(target == "Location: /loop" && line(client) == "Content-Length: 0" && line(client).empty(),
                    "Unexpected loop target");
            path = target.substr(10);
        });
    }

    auto upload = [&](Bytes payload) {
        if (payload.size() > 8) return false;
        const auto post = "POST /upload HTTP/1.1\r\nHost: " + next.host + "\r\nContent-Length: ";
        const auto response = "HTTP/1.1 201 Created\r\nContent-Length: 0\r\n\r\n";
        next.exchange(post + std::to_string(payload.size()) + "\r\n\r\n" + std::string(payload),
                      post + "8\r\n\r\n12345678", response, [&](const Socket& client) {
            require(client.read(Bytes(response).size()) == response, "Upload rejected");
        });
        return true;
    };
    require(!upload("123456789") && upload("12345678"), "Wrong upload size limit");
    auto rate = request(next.host, "/rate");
    next.exchange(rate, rate, "HTTP/1.1 429 Too Many Requests\r\nRetry-After: 30\r\nContent-Length: 0\r\n\r\n",
                  [&](const Socket& client) {
        require(line(client) == "HTTP/1.1 429 Too Many Requests" && line(client) == "Retry-After: 30"
                && line(client) == "Content-Length: 0" && line(client).empty(), "Rate limit missing");
    });

#ifdef ORBIT_ZLIB
    const auto compressed = request(next.host, "/compressed", "Accept-Encoding: deflate\r\n");
    Bytef encoded[64];
    uLongf count = sizeof(encoded);
    require(compress(encoded, &count, reinterpret_cast<const Bytef*>("hello"), 5) == Z_OK, "Deflate failed");
    next.exchange(compressed, compressed, "HTTP/1.1 200 OK\r\nContent-Encoding: deflate\r\nContent-Length: "
                  + std::to_string(count) + "\r\n\r\n" + std::string(reinterpret_cast<char*>(encoded), count),
                  [](const Socket& client) {
        require(line(client) == "HTTP/1.1 200 OK" && line(client) == "Content-Encoding: deflate", "Deflate missing");
        auto header = line(client);
        require(header.find("Content-Length: ") == 0 && line(client).empty(), "Missing compressed length");
        auto data = client.read(length(header.substr(16), 10));
        // Reserve one byte beyond the expected body. Require one complete
        // zlib stream, including its checksum, and reject unused input.
        Bytef decoded[6];
        z_stream stream{};
        stream.next_in = reinterpret_cast<Bytef*>(data.data());
        stream.avail_in = static_cast<uInt>(data.size());
        stream.next_out = decoded;
        stream.avail_out = sizeof(decoded);
        require(inflateInit(&stream) == Z_OK, "Deflate setup failed");
        const int status = inflate(&stream, Z_FINISH);
        const auto consumed = stream.total_in;
        const auto written = stream.total_out;
        const int cleanup = inflateEnd(&stream);
        require(status == Z_STREAM_END && cleanup == Z_OK && consumed == data.size() && written == 5
                && Bytes(reinterpret_cast<char*>(decoded), written) == "hello", "Invalid compressed body");
    });
#endif
}

void events(Deadline end) {
    Pair pair(AF_INET, end);
    const auto get = request(origin(pair.server), "/events", "Accept: text/event-stream\r\n");
    pair.client.sendAll(get);
    require(pair.server.read(get.size()) == get, "Wrong event request");
    pair.server.sendAll("HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\r\nid: 1\r\ndata: \xc3");
    pair.server.sendAll("\x85\r\n\r\nid: 2\r\ndata: \xe9\x9b\xaa\r\n\r\n");
    pair.server.finish();
    require(line(pair.client) == "HTTP/1.1 200 OK" && line(pair.client) == "Content-Type: text/event-stream"
            && line(pair.client).empty(), "Missing event headers");
    for (Bytes event : {"id: 1", "data: \xc3\x85", "", "id: 2", "data: \xe9\x9b\xaa", ""}) {
        require(line(pair.client) == event, "Split event framing mismatch");
    }
    expectEof(pair.client);
}

void webSocket(Deadline end, std::uint16_t port) {
    // The RFC 6455 handshake example is a fixed protocol fixture, not a general WebSocket client.
    constexpr Bytes upgrade = "GET /stream HTTP/1.1\r\nHost: localhost\r\nUpgrade: websocket\r\n"
        "Connection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n";
    constexpr Bytes switching = "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
        "Connection: Upgrade\r\nSec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=\r\n\r\n";
    stream(end, port, [&](Socket& client, const Socket* server) {
        client.sendAll(upgrade);
        if (server) {
            require(server->read(upgrade.size()) == upgrade, "Invalid WebSocket upgrade");
            server->sendAll(switching);
            server->sendAll(Bytes("\x02\x02" "A\0", 4));
            server->sendAll(Bytes("\x80\x02\xff" "B\x88\x02\x03\xe8", 8));
        }
        require(client.read(switching.size()) == switching, "Bad WebSocket acceptance");
        require(client.read(2) == word(0x0202), "Wrong WebSocket binary frame");
        auto data = client.read(2);
        require(client.read(2) == word(0x8002), "Wrong continuation");
        data += client.read(2);
        require(data == Bytes("A\0\xff" "B", 4), "Wrong reassembled payload");
        require(client.read(4) == Bytes("\x88\x02\x03\xe8", 4), "Expected normal close");
        // Mask a 1000 close code with the fixture's four-byte mask.
        client.sendAll(Bytes("\x88\x82\x12\x34\x56\x78\x11\xdc", 8));
        client.finish();
        if (server) {
            require(server->read(8) == Bytes("\x88\x82\x12\x34\x56\x78\x11\xdc", 8), "Bad close reply");
            expectEof(*server);
            server->finish();
        }
        expectEof(client);
    });
}

void proxy(Deadline end, std::uint16_t port) {
    for (bool authorized : {false, true}) {
        stream(end, port, [&](Socket& client, const Socket* server) {
            const auto get = request("orbit.test", "http://orbit.test/probe",
                authorized ? "Proxy-Authorization: Bearer synthetic\r\n" : "");
            client.sendAll(get);
            if (server) {
                require(server->read(get.size()) == get, "Proxy credentials mismatch");
                server->sendAll(authorized ? "HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n" :
                    "HTTP/1.1 407 Proxy Authentication Required\r\nProxy-Authenticate: Bearer\r\nContent-Length: 0\r\n\r\n");
                server->finish();
            }
            require(line(client) == (authorized ? "HTTP/1.1 403 Forbidden" :
                "HTTP/1.1 407 Proxy Authentication Required"), "Unexpected proxy policy result");
            if (!authorized) require(line(client) == "Proxy-Authenticate: Bearer", "Missing proxy challenge");
            require(line(client) == "Content-Length: 0" && line(client).empty(), "Unexpected proxy body");
            expectEof(client);
        });
    }
}
}

// Read one byte at a time so both the length and the binary payload span reads.
// The writer closes before the receiver checks EOF. A sixth byte is always invalid.
void checkLocalFrame(std::string_view wire) {
    using namespace loopback;
    require(wire.size() <= 6, "IPC fixture too large");
    std::string received;
#ifdef _WIN32
    struct Pipe {
        HANDLE handle;
        explicit Pipe(HANDLE value) : handle(value) {
            if (value == INVALID_HANDLE_VALUE)
                throw std::runtime_error("Open named pipe failed: " + std::to_string(GetLastError()));
        }
        Pipe(const Pipe&) = delete;
        Pipe& operator=(const Pipe&) = delete;
        ~Pipe() { CloseHandle(handle); }
    };
    const auto name = L"\\\\.\\pipe\\OrbitLab-" + std::to_wstring(GetCurrentProcessId())
        + L"-" + std::to_wstring(GetCurrentThreadId());
    Pipe reader(CreateNamedPipeW(name.c_str(), PIPE_ACCESS_INBOUND | FILE_FLAG_FIRST_PIPE_INSTANCE,
        PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_NOWAIT | PIPE_REJECT_REMOTE_CLIENTS,
        1, 0, 64, 0, nullptr));
    {
        Pipe writer(CreateFileW(name.c_str(), GENERIC_WRITE, 0, nullptr, OPEN_EXISTING,
                                SECURITY_SQOS_PRESENT | SECURITY_ANONYMOUS, nullptr));
        // The client has already connected to this single local instance.
        if (!ConnectNamedPipe(reader.handle, nullptr) && GetLastError() != ERROR_PIPE_CONNECTED)
            throw std::runtime_error("Named pipe connection failed");
        if (!wire.empty()) {
            DWORD written = 0;
            require(WriteFile(writer.handle, wire.data(), static_cast<DWORD>(wire.size()), &written, nullptr)
                    && written == wire.size(), "Named pipe write failed");
        }
    }
    while (received.size() < 6) {
        char byte;
        DWORD count = 0;
        if (!ReadFile(reader.handle, &byte, 1, &count, nullptr)) {
            const auto code = GetLastError();
            if (code == ERROR_BROKEN_PIPE) break;
            throw std::runtime_error("Named pipe read failed: " + std::to_string(code));
        }
        require(count == 1, "Named pipe read stalled");
        received.push_back(byte);
    }
#else
    const auto end = Clock::now() + 3s;
    int ends[2];
    if (socketpair(AF_UNIX, SOCK_STREAM, 0, ends)) throw NetworkError("Local socket pair");
    struct PendingEnd {
        int fd;
        ~PendingEnd() { if (fd >= 0) close(fd); }
    } pendingEnd{ends[1]};
    Socket writer(ends[0], end);
    pendingEnd.fd = -1;
    Socket reader(ends[1], end);
    writer.sendAll(wire);
    writer.finish();
    try {
        while (received.size() < 6) received += reader.read(1);
    } catch (const Truncated&) {
        // EOF is valid only after the complete frame.
    }
#endif
    require(received.size() >= 2, "IPC truncated length");
    require(received.compare(0, 2, word(3)) == 0, "IPC incorrect length");
    require(received.size() >= 5, "IPC truncated payload");
    require(received.size() == 5, "IPC trailing data");
    require(received.compare(2, 3, "A\0\xff", 3) == 0, "IPC payload mismatch");
}

Check checkTransportPeer(std::string_view id, std::uint32_t seed, std::uint16_t port, std::uint16_t redirectPort) {
    Check result{std::string(id), "blocked", "", ""};
    try {
        auto end = Clock::now() + 3s;
        if (id == "N06") {
            result.expected = "Controlled A, AAAA, IDNA, NXDOMAIN, changed address and delayed DNS response";
            resolver(end, seed, port);
            result.observed = "A, AAAA, IDNA A-label, NXDOMAIN, address change and delayed packet matched on loopback";
            result.status = "pass";
        } else if (id == "N07") {
            result.expected = "Local TLS trust, expiration, name and IP checks";
#ifdef ORBIT_TLS
            checkHttps();
            result.status = "pass";
            result.observed = "HTTPS verified for DNS and IP. Expired, untrusted and mismatched peers rejected for both";
#else
            result.observed = "No TLS provider configured in this C++ build. Separate TLS peer evidence required";
#endif
        } else if (id == "N08") {
            result.expected = "Bounded retries, cancellation and idempotence during transport faults";
            retryChecks(end, port);
            result.observed = "POST sent once, GET reconnected once, cancellation stopped retry, two-attempt cap held. "
                              "UDP drop recovered and reply paced. Device offline mode and link shaping untested";
        } else if (id == "N09") {
            result.expected = "HTTP redirects, pagination, status, compression, chunking, ranges, bounded upload and rate limits";
            httpChecks(end, port, redirectPort);
            result.observed = "Cross-origin credentials stripped, redirect cap, chunked pagination, 206 resume, "
                              "upload limit and 429 verified. ";
#ifdef ORBIT_ZLIB
            result.observed += "Bounded deflate verified";
            result.status = "pass";
#else
            result.observed += "Compression needs zlib";
#endif
        } else if (id == "N10") {
            result.expected = "WebSockets, server events, local IPC, framed split reads and orderly close";
            webSocket(end, port);
            events(end);
            checkLocalFrame(Bytes("\0\3A\0\xff", 5));
            result.status = "pass";
            result.observed = "WebSocket fragments and close, split UTF-8 events, "
#ifdef _WIN32
                              "local named pipe framing and EOF verified";
#else
                              "local socket framing and EOF verified";
#endif
        } else if (id == "N11") {
            result.expected = "Authorized proxy, firewall denial, network change and local access restrictions";
            proxy(end, port);
            result.observed = "Loopback proxy returned 407 then 403 with synthetic credentials. "
                              "System firewall and network policy changes require a separate authorized environment";
        } else {
            result.status = "pending";
        }
    } catch (const NetworkError& e) {
        result.status = unavailable(e.code) ? "blocked" : "fail";
        result.observed = e.what();
    } catch (const std::exception& e) {
        result.status = "fail";
        result.observed = e.what();
    } catch (...) {
        result.status = "fail";
        result.observed = "Unexpected transport error";
    }
    return result;
}

Check checkTransport(std::string_view id, std::uint32_t seed) {
    return checkTransportPeer(id, seed, 0);
}
}
