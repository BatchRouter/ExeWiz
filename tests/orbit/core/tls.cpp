#include "tls.hpp"
#include "loopback.hpp"
#include <mbedtls/ctr_drbg.h>
#include <mbedtls/entropy.h>
#include <mbedtls/ssl.h>
#include <mbedtls/x509_crt.h>
#include <psa/crypto.h>
#include <mutex>
#include <thread>

namespace orbit {
namespace {
using namespace loopback;
constexpr Bytes request = "GET /probe HTTP/1.0\r\n\r\n";
constexpr Bytes response = "HTTP/1.0 200 OK\r\n\r\n";

void checked(int code, const char* operation) {
    if (code != 0) throw std::runtime_error(std::string(operation) + " returned " + std::to_string(code));
}

template<class T, void (*Init)(T*), void (*Free)(T*)>
struct Context {
    T value;
    Context() { Init(&value); }
    ~Context() { Free(&value); }
    Context(const Context&) = delete;
    Context& operator=(const Context&) = delete;
};
using Certificate = Context<mbedtls_x509_crt, mbedtls_x509_crt_init, mbedtls_x509_crt_free>;
using Key = Context<mbedtls_pk_context, mbedtls_pk_init, mbedtls_pk_free>;

struct Random {
    Context<mbedtls_entropy_context, mbedtls_entropy_init, mbedtls_entropy_free> entropy;
    Context<mbedtls_ctr_drbg_context, mbedtls_ctr_drbg_init, mbedtls_ctr_drbg_free> rng;
    Random() {
        checked(psa_crypto_init(), "PSA initialization");
        checked(mbedtls_ctr_drbg_seed(&rng.value, mbedtls_entropy_func, &entropy.value, nullptr, 0), "Random seed");
    }
};

struct Identity {
    Key key;
    Certificate certificate;
    const char* name;

    Identity(Random& random, const char* subject, unsigned char serial,
             Identity* authority = nullptr, bool expired = false) : name(subject) {
        checked(mbedtls_pk_setup(&key.value, mbedtls_pk_info_from_type(MBEDTLS_PK_ECKEY)), "Key setup");
        checked(mbedtls_ecp_gen_key(MBEDTLS_ECP_DP_SECP256R1, mbedtls_pk_ec(key.value),
                                    mbedtls_ctr_drbg_random, &random.rng.value), "Ephemeral key");
        Context<mbedtls_x509write_cert, mbedtls_x509write_crt_init, mbedtls_x509write_crt_free> writer;
        auto* crt = &writer.value;
        mbedtls_x509write_crt_set_md_alg(crt, MBEDTLS_MD_SHA256);
        mbedtls_x509write_crt_set_subject_key(crt, &key.value);
        mbedtls_x509write_crt_set_issuer_key(crt, authority ? &authority->key.value : &key.value);
        checked(mbedtls_x509write_crt_set_serial_raw(crt, &serial, 1), "Certificate serial");
        checked(mbedtls_x509write_crt_set_subject_name(crt, name), "Subject");
        checked(mbedtls_x509write_crt_set_issuer_name(crt, authority ? authority->name : name), "Issuer");
        checked(mbedtls_x509write_crt_set_validity(crt, "20200101000000",
                expired ? "20210101000000" : "20491231235959"), "Validity");
        checked(mbedtls_x509write_crt_set_basic_constraints(crt, !authority, -1), "CA constraint");
        if (authority) {
            unsigned char dns[] = "orbit.test", ip[] = {127,0,0,1};
            mbedtls_x509_san_list host{}, address{};
            host.node.type = MBEDTLS_X509_SAN_DNS_NAME;
            host.node.san.unstructured_name.p = dns;
            host.node.san.unstructured_name.len = sizeof(dns)-1;
            host.next = &address;
            address.node.type = MBEDTLS_X509_SAN_IP_ADDRESS;
            address.node.san.unstructured_name.p = ip;
            address.node.san.unstructured_name.len = sizeof(ip);
            checked(mbedtls_x509write_crt_set_subject_alternative_name(crt, &host), "DNS and IP names");
        }
        unsigned char der[2048];
        int n = mbedtls_x509write_crt_der(crt, der, sizeof(der), mbedtls_ctr_drbg_random, &random.rng.value);
        require(n > 0 && n <= static_cast<int>(sizeof(der)), "Certificate encoding failed");
        checked(mbedtls_x509_crt_parse_der(&certificate.value, der + sizeof(der) - n, n), "Certificate parsing");
    }
};

int receive(void* context, unsigned char* data, std::size_t size) {
    auto& socket = *static_cast<Socket*>(context);
    int n = static_cast<int>(recv(socket.fd, reinterpret_cast<char*>(data), static_cast<int>(size), 0));
    if (n >= 0) return n;
    int error = lastError();
    return pending(error) || interrupted(error) ? MBEDTLS_ERR_SSL_WANT_READ : MBEDTLS_ERR_SSL_INTERNAL_ERROR;
}

int transmit(void* context, const unsigned char* data, std::size_t size) {
    try {
        static_cast<Socket*>(context)->sendAll(Bytes(reinterpret_cast<const char*>(data), size));
        return static_cast<int>(size);
    } catch (...) {
        return MBEDTLS_ERR_SSL_INTERNAL_ERROR;
    }
}

struct Endpoint {
    Context<mbedtls_ssl_config, mbedtls_ssl_config_init, mbedtls_ssl_config_free> config;
    Context<mbedtls_ssl_context, mbedtls_ssl_init, mbedtls_ssl_free> ssl;
    Socket& socket;

    Endpoint(Random& random, Socket& peer, Certificate* ca, const char* name, Identity* server = nullptr)
        : socket(peer) {
        auto* conf = &config.value;
        checked(mbedtls_ssl_config_defaults(conf, server ? MBEDTLS_SSL_IS_SERVER : MBEDTLS_SSL_IS_CLIENT,
                MBEDTLS_SSL_TRANSPORT_STREAM, MBEDTLS_SSL_PRESET_DEFAULT), "TLS configuration");
        mbedtls_ssl_conf_rng(conf, mbedtls_ctr_drbg_random, &random.rng.value);
        if (server) {
            checked(mbedtls_ssl_conf_own_cert(conf, &server->certificate.value, &server->key.value), "Server identity");
        } else {
            mbedtls_ssl_conf_authmode(conf, MBEDTLS_SSL_VERIFY_REQUIRED);
            mbedtls_ssl_conf_ca_chain(conf, &ca->value, nullptr);
        }
        checked(mbedtls_ssl_setup(&ssl.value, conf), "TLS session");
        if (!server) checked(mbedtls_ssl_set_hostname(&ssl.value, name), "Peer identity");
        mbedtls_ssl_set_bio(&ssl.value, &socket, transmit, receive, nullptr);
    }

    void send(Bytes message) {
        while (!message.empty()) {
            int n = mbedtls_ssl_write(&ssl.value, reinterpret_cast<const unsigned char*>(message.data()), message.size());
            require(n > 0, "TLS write failed");
            message.remove_prefix(static_cast<std::size_t>(n));
        }
    }

    void expect(Bytes expected) {
        unsigned char buffer[64];
        while (!expected.empty()) {
            if (Clock::now() >= socket.deadline) throw Timeout();
            int n = mbedtls_ssl_read(&ssl.value, buffer, std::min(sizeof(buffer), expected.size()));
            if (n == MBEDTLS_ERR_SSL_WANT_READ) { socket.wait(false); continue; }
            if (n == MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET) continue;
            require(n > 0 && Bytes(reinterpret_cast<char*>(buffer), n) == expected.substr(0, n),
                    "Unexpected HTTPS payload");
            expected.remove_prefix(static_cast<std::size_t>(n));
        }
    }
};

// Drive both nonblocking endpoints on one worker. A timeout or an unrelated
// handshake failure can never satisfy a negative certificate check.
std::string exchange(Endpoint& client, Endpoint* server) {
    bool ready = false, served = !server;
    while (!ready || !served) {
        if (Clock::now() >= client.socket.deadline) throw Timeout();
        if (!ready) {
            int rc = mbedtls_ssl_handshake(&client.ssl.value);
            if (rc == MBEDTLS_ERR_X509_CERT_VERIFY_FAILED) {
                switch (mbedtls_ssl_get_verify_result(&client.ssl.value)) {
                case MBEDTLS_X509_BADCERT_EXPIRED: return "expired";
                case MBEDTLS_X509_BADCERT_NOT_TRUSTED: return "untrusted";
                case MBEDTLS_X509_BADCERT_CN_MISMATCH: return "mismatch";
                default: throw std::runtime_error("Unexpected certificate failure");
                }
            }
            if (rc != MBEDTLS_ERR_SSL_WANT_READ) {
                checked(rc, "Client handshake");
                require(mbedtls_ssl_get_verify_result(&client.ssl.value) == 0, "TLS peer not verified");
                ready = true;
            }
        }
        if (!served) {
            int rc = mbedtls_ssl_handshake(&server->ssl.value);
            if (rc != MBEDTLS_ERR_SSL_WANT_READ) {
                checked(rc, "Server handshake");
                served = true;
            }
        }
        if (!ready || !served) {
            if (server) std::this_thread::sleep_for(1ms);
            else client.socket.wait(false);
        }
    }
    client.send(request);
    if (server) { server->expect(request); server->send(response); }
    client.expect(response);
    return "verified";
}

// The default Mbed TLS build has shared PSA state. Keep fixture runs serialized.
std::mutex tlsGuard;
}

void checkHttps() {
    std::lock_guard<std::mutex> lock(tlsGuard);
    const auto end = Clock::now() + 10s;
    Random random;
    Identity ca(random, "CN=Orbit temporary CA", 1), other(random, "CN=Other temporary CA", 2);
    // Even a matching common name cannot override the DNS SAN.
    Identity valid(random, "CN=wrong.test", 3, &ca), expired(random, "CN=wrong.test", 4, &ca, true);
    Identity unknown(random, "CN=wrong.test", 5, &other);
    auto test = [&](const char* name, Identity& leaf, Bytes expected) {
        Pair pair(AF_INET, end);
        Endpoint client(random, pair.client, &ca.certificate, name);
        Endpoint server(random, pair.server, nullptr, nullptr, &leaf);
        auto actual = exchange(client, &server);
        if (actual != expected) throw std::runtime_error(std::string(name) + " expected "
            + std::string(expected) + ", got " + actual);
    };
    for (auto name : {"orbit.test", "127.0.0.1"}) {
        test(name, valid, "verified");
        test(name, expired, "expired");
        test(name, unknown, "untrusted");
    }
    test("wrong.test", valid, "mismatch");
    test("127.0.0.2", valid, "mismatch");
}

std::string probeHttps(std::uint16_t port, const char* identity, std::string_view caDer) {
    std::lock_guard<std::mutex> lock(tlsGuard);
    Random random;
    Certificate ca;
    checked(mbedtls_x509_crt_parse_der(&ca.value, reinterpret_cast<const unsigned char*>(caDer.data()),
                                       caDer.size()), "External CA");
    Socket peer(AF_INET, SOCK_STREAM, Clock::now() + 5s);
    Address target(AF_INET, port);
#ifdef ORBIT_EMULATOR_HTTPS
    // Android Emulator maps this fixed address to the development host's 127.0.0.1.
    auto& ipv4 = *reinterpret_cast<sockaddr_in*>(target.data());
    require(inet_pton(AF_INET, "10.0.2.2", &ipv4.sin_addr) == 1, "Invalid emulator alias");
#endif
    peer.connectTo(target);
    Endpoint client(random, peer, &ca, identity);
    return exchange(client, nullptr);
}
}
