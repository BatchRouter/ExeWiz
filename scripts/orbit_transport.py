"""Run independent, loopback-only transport controls.

python3 scripts/orbit_transport.py /path/to/orbit_transport_test [--output report.json]

The executable exercises C++ clients against Python peers. The TLS comparison
also uses a separate Python reference client. Both use temporary certificates
from the optional cryptography package. No machine trust is changed.
Exit 1 indicates an unexpected result, 3 indicates incomplete coverage and 0
indicates full coverage. JSON separates the control outcomes from catalog status.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
import json
from pathlib import Path
import select
import socket
import ssl
import struct
import subprocess
import tempfile
import time
import zlib

LOCAL = "127.0.0.1"
CASES = ("N06", "N07", "N08", "N09", "N10", "N11")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def listener(udp=False):
    peer = socket.socket(socket.AF_INET, socket.SOCK_DGRAM if udp else socket.SOCK_STREAM)
    try:
        peer.settimeout(5)
        peer.bind((LOCAL, 0))
        if not udp:
            peer.listen(4)
        return peer
    except BaseException:
        peer.close()
        raise


def read(conn, size):
    data = b""
    while len(data) < size:
        part = conn.recv(size - len(data))
        require(part, "Incomplete client request")
        data += part
    return data


def dns(peer, corrupt):
    records = [("orbit", 1, LOCAL), ("orbit", 28, "::1"), ("bücher", 1, LOCAL),
               ("missing", 1, None), ("orbit", 1, "127.0.0.2"), ("slow", 1, LOCAL)]
    source = None
    for tx, (name, kind, ip) in enumerate(records, 0x1234):
        packet, sender = peer.recvfrom(1024)
        source = source or sender
        require(source == sender and sender[0] == LOCAL, "Unexpected DNS source")
        label = name.encode("idna")
        question = bytes([len(label)]) + label + b"\x04test\0" + struct.pack("!HH", kind, 1)
        require(packet == struct.pack("!6H", tx, 256, 1, 0, 0, 0) + question, "Wrong DNS question")
        reply = struct.pack("!6H", tx + int(corrupt), 0x8180 if ip else 0x8183, 1, int(bool(ip)), 0, 0)
        reply += question
        if ip:
            value = ip_address(ip).packed
            reply += struct.pack("!HHHIH", 0xc00c, kind, 1, 0, len(value)) + value
        if name == "slow":
            time.sleep(0.1)
        peer.sendto(reply, sender)
        if corrupt:
            return


def exchange(peer, request, response=b"", *, reject=False):
    conn, addr = peer.accept()
    with conn:
        require(addr[0] == LOCAL, "Non-loopback HTTP client")
        conn.settimeout(5)
        require(read(conn, len(request)) == request, "Unexpected HTTP method, path, headers or body")
        if reject:
            conn.sendall(response)
            return
        if response:
            conn.sendall(response[:-1])
            time.sleep(0.005)
            conn.sendall(response[-1:])
        conn.shutdown(socket.SHUT_WR)
        require(conn.recv(1) == b"", "Trailing HTTP request data")


def retry(peer, corrupt):
    for index, path in enumerate(["counter", "retry", "retry", "cancel", "limit", "limit"]):
        post = index == 0
        request = (b"POST " if post else b"GET ") + b"/" + path.encode()
        request += b" HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n"
        request += b"Content-Length: 1\r\n\r\n1" if post else b"\r\n"
        if index == 2:
            header = b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n"
            exchange(peer, request, header + (b"NO" if corrupt else b"OK"), reject=corrupt)
            if corrupt:
                return
        else:
            exchange(peer, request)


HTTP_RESULT = ("Cross-origin credentials stripped, redirect cap, chunked pagination, 206 resume, "
               "upload limit and 429 verified. Bounded deflate verified")
HTTP_FAILURES = {
    "redirect": "Unexpected redirect target",
    "link": "Unexpected page link",
    "chunk": "Oversized chunk",
    "range": "Wrong partial content",
    "retry": "Rate limit missing",
    "size": "Invalid HTTP size",
    "checksum": "Invalid compressed body",
    "short": "Invalid compressed body",
    "trailing": "Invalid compressed body",
    "expanded": "Invalid compressed body",
    "content": "Invalid compressed body",
}


def http(first, second, fault):
    a, b = [f"127.0.0.1:{sock.getsockname()[1]}".encode() for sock in (first, second)]

    def get(host, path, extra=b""):
        return b"GET " + path + b" HTTP/1.1\r\nHost: " + host + b"\r\n" + extra + b"\r\n"

    empty = b"Content-Length: 0\r\n\r\n"
    target = a if fault == "redirect" else b
    exchange(first, get(a, b"/start", b"Authorization: Bearer synthetic\r\n"),
             b"HTTP/1.1 302 Found\r\nLocation: http://" + target + b"/page/1\r\n" + empty, reject=fault == "redirect")
    if fault == "redirect":
        return
    page = b"HTTP/1.1 200 OK\r\nLink: </page/2>; rel=next\r\nTransfer-Encoding: chunked\r\n\r\n"
    if fault == "link":
        exchange(second, get(b, b"/page/1"), page.replace(b"/page/2", b"/page/3"), reject=True)
        return
    if fault == "chunk":
        exchange(second, get(b, b"/page/1"), page + b"4\r\n", reject=True)
        return
    exchange(second, get(b, b"/page/1"), page + b"1\r\na\r\n2\r\nbc\r\n0\r\n\r\n")
    exchange(second, get(b, b"/page/2"), b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nAB")
    partial = b"HTTP/1.1 206 Partial Content\r\nContent-Range: bytes 2-4/5\r\nContent-Length: 3\r\n\r\nCDE"
    if fault == "range":
        partial = partial.replace(b"2-4/5", b"1-3/5")
    exchange(second, get(b, b"/page/2", b"Range: bytes=2-\r\n"), partial, reject=fault == "range")
    if fault == "range":
        return
    for _ in range(2):
        exchange(second, get(b, b"/loop"), b"HTTP/1.1 302 Found\r\nLocation: /loop\r\n" + empty)
    exchange(second, b"POST /upload HTTP/1.1\r\nHost: " + b + b"\r\nContent-Length: 8\r\n\r\n12345678",
             b"HTTP/1.1 201 Created\r\n" + empty)
    delay = b"31" if fault == "retry" else b"30"
    exchange(second, get(b, b"/rate"), b"HTTP/1.1 429 Too Many Requests\r\nRetry-After: " + delay
             + b"\r\n" + empty, reject=fault == "retry")
    if fault == "retry":
        return
    # Send a stored block rather than the native fixture's default compression.
    data = zlib.compress(b"hello", 0)
    if fault == "checksum":
        data = data[:-1] + bytes([data[-1] ^ 1])
    elif fault == "short":
        data = data[:-1]
    elif fault == "trailing":
        data += b"!"
    elif fault == "expanded":
        data = zlib.compress(b"hello" * 100)
    elif fault == "content":
        data = zlib.compress(b"HELLO")
    size = 65 if fault == "size" else len(data)
    exchange(second, get(b, b"/compressed", b"Accept-Encoding: deflate\r\n"),
             b"HTTP/1.1 200 OK\r\nContent-Encoding: deflate\r\nContent-Length: "
             + str(size).encode() + b"\r\n\r\n" + data, reject=bool(fault))


def websocket(peer, corrupt):
    conn, addr = peer.accept()
    with conn:
        conn.settimeout(5)
        request = (b"GET /stream HTTP/1.1\r\nHost: localhost\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                   b"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n")
        require(addr[0] == LOCAL and read(conn, len(request)) == request, "Invalid WebSocket upgrade")
        conn.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                     b"Connection: Upgrade\r\nSec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=\r\n\r\n")
        conn.sendall(b"\x02\x02A\0")
        if corrupt:
            conn.sendall(b"\x81\x02")
            return
        conn.sendall(b"\x80\x02\xffB\x88\x02\x03\xe8")
        require(read(conn, 2) == b"\x88\x82", "Expected masked WebSocket close")
        mask, value = read(conn, 4), read(conn, 2)
        require(bytes(a ^ b for a, b in zip(mask, value)) == b"\x03\xe8", "Incorrect close code")
        require(conn.recv(1) == b"", "Expected EOF after close")


def proxy(peer, corrupt):
    prefix = b"GET http://orbit.test/probe HTTP/1.1\r\nHost: orbit.test\r\n"
    if corrupt:
        exchange(peer, prefix + b"\r\n", b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n", reject=True)
        return
    exchange(peer, prefix + b"\r\n", b"HTTP/1.1 407 Proxy Authentication Required\r\n"
             b"Proxy-Authenticate: Bearer\r\nContent-Length: 0\r\n\r\n")
    exchange(peer, prefix + b"Proxy-Authorization: Bearer synthetic\r\n\r\n",
             b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")


def drive(client, case, corrupt):
    if case == "N09" and corrupt is True:
        corrupt = "redirect"
    with ExitStack() as stack:
        peers = [stack.enter_context(listener(case == "N06"))]
        if case == "N09":
            peers.append(stack.enter_context(listener()))
        argv = [client, case, *(str(s.getsockname()[1]) for s in peers)]
        process = stack.enter_context(subprocess.Popen(argv, stdin=subprocess.DEVNULL,
                                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
        try:
            if case == "N09":
                http(*peers, corrupt)
            else:
                {"N06": dns, "N08": retry, "N10": websocket, "N11": proxy}[case](peers[0], corrupt)
            output, errors = process.communicate(timeout=5)
            require(not errors and not select.select(peers, [], [], 0)[0], "Unexpected diagnostics or extra requests")
            if corrupt:
                reason = HTTP_FAILURES[corrupt] if case == "N09" else {
                    "N06": "DNS record mismatch", "N08": "Bad retry response",
                    "N10": "Wrong continuation", "N11": "Unexpected proxy policy result"}[case]
                require(process.returncode == 1 and output.strip() == f"{case} fail {reason}",
                        f"Expected {reason}, got {output!r}")
            else:
                status = {0: "pass", 3: "blocked"}.get(process.returncode)
                require(status and output.startswith(f"{case} {status} "), f"{case} failed with {output!r}")
            return output.strip()
        finally:
            if process.poll() is None:
                process.kill()


def check_http(rows):
    matches = [row for row in rows if row["id"] == "N09"]
    require(len(matches) == 1 and matches[0]["status"] == "pass"
            and matches[0]["observed"] == HTTP_RESULT, "N09 HTTP or deflate evidence mismatch")


def http_controls(client):
    good = drive(client, "N09", False)
    require(good == "N09 pass " + HTTP_RESULT, f"Incomplete N09 peer result: {good}")
    failures = {name: drive(client, "N09", name) for name in HTTP_FAILURES}
    recovery = drive(client, "N09", False)
    require(recovery == good, "N09 failed after invalid responses")
    return {"valid": good, "rejected": failures, "recovery": recovery}


def streaming_result(windows):
    channel = "named pipe" if windows else "socket"
    return f"WebSocket fragments and close, split UTF-8 events, local {channel} framing and EOF verified"


def check_streaming(rows, windows):
    matches = [row for row in rows if row["id"] == "N10"]
    require(len(matches) == 1 and matches[0]["status"] == "pass"
            and matches[0]["observed"] == streaming_result(windows),
            "N10 streaming or local IPC evidence mismatch")


def streaming_controls(client, windows):
    good = drive(client, "N10", False)
    require(good == "N10 pass " + streaming_result(windows), f"Incomplete N10 peer result: {good}")
    return {"valid": good, "invalid": drive(client, "N10", True)}


def tls_controls(native=None):
    """Use identical temporary server credentials for the reference and native clients."""
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization as serial
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.x509.oid import NameOID
    except ImportError:
        return {"status": "blocked", "reason": "Optional cryptography module unavailable"}

    now = datetime.now(timezone.utc)
    dns_name = "ewz.test" if native else "orbit.test"

    def issue(common_name, issuer=None, expired=False):
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name)])
        ca = issuer is None
        signer, authority = (key, name) if ca else (issuer[0], issuer[1].subject)
        builder = (x509.CertificateBuilder().subject_name(name).issuer_name(authority)
                   .serial_number(x509.random_serial_number()).public_key(key.public_key())
                   .not_valid_before(now - timedelta(days=3 if not ca else 4))
                   .not_valid_after(now + timedelta(days=-1 if expired else 1))
                   .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True))
        if not ca:
            names = [x509.DNSName(dns_name), x509.IPAddress(ip_address(LOCAL))]
            builder = builder.add_extension(x509.SubjectAlternativeName(names), critical=False)
        return key, builder.sign(signer, hashes.SHA256())

    ca = issue("Loopback CA")
    client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    client.load_verify_locations(cadata=ca[1].public_bytes(serial.Encoding.PEM).decode("ascii"))
    require(client.check_hostname and client.verify_mode == ssl.CERT_REQUIRED, "TLS verification disabled")
    valid = issue("wrong.test", ca)
    expired = issue("wrong.test", ca, expired=True)
    unknown = issue("wrong.test", issue("Untrusted CA"))
    outcomes, observed = [], []
    with tempfile.TemporaryDirectory(prefix="orbit-tls-") as root, ThreadPoolExecutor(max_workers=1) as pool:
        cert_file = Path(root) / "server.pem"
        for name, wrong in ((dns_name, "wrong.test"), (LOCAL, "127.0.0.2")):
            for label, identity, leaf, expected in (
                ("intended", name, valid, {0}), ("expired", name, expired, {10}),
                ("unknown CA", name, unknown, {20, 21}), ("mismatch", wrong, valid, {62, 64}),
            ):
                key, cert = leaf
                cert_file.write_bytes(cert.public_bytes(serial.Encoding.PEM) + key.private_bytes(
                    serial.Encoding.PEM, serial.PrivateFormat.PKCS8, serial.NoEncryption()))
                server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                server.load_cert_chain(cert_file)
                cert_file.unlink()
                with listener() as peer:
                    served = pool.submit(serve_tls, peer, server)
                    code = 0
                    try:
                        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as raw:
                            raw.settimeout(4)
                            raw.connect(peer.getsockname())
                            with client.wrap_socket(raw, server_hostname=identity) as conn:
                                conn.sendall(b"GET /probe HTTP/1.0\r\n\r\n")
                                require(read(conn, 19) == b"HTTP/1.0 200 OK\r\n\r\n", "Unexpected TLS response")
                    except ssl.SSLCertVerificationError as error:
                        code = error.verify_code
                    requests = served.result(timeout=6)
                    require(code in expected and requests == int(code == 0),
                            f"TLS {name}, {label}: verify code {code}, {requests} requests")
                    outcomes.append({"identity": name, "case": label, "verify_code": code, "requests": requests})
                if native is None:
                    continue
                with listener() as peer:
                    if callable(native):
                        peer.settimeout(45)  # Android may cold-start instrumentation.
                    served = pool.submit(serve_tls, peer, server)
                    port = peer.getsockname()[1]
                    authority = ca[1].public_bytes(serial.Encoding.DER)
                    verdict = {"intended": "verified", "unknown CA": "untrusted"}.get(label, label)
                    if callable(native):
                        row = native(len(observed), port, identity, authority)
                        require(row["verdict"] == verdict and row["identity"] == identity,
                                f"Wrong mobile TLS verdict for {identity} {label}: {row}")
                    else:
                        proc = subprocess.run([native, "N07", str(port), identity], input=authority,
                                              capture_output=True, timeout=8)
                        require(proc.returncode == int(code != 0) and not proc.stderr
                                and proc.stdout.splitlines() == [verdict.encode("ascii")],
                                f"Native TLS {identity} {label}: exit {proc.returncode}, "
                                f"{proc.stdout!r} {proc.stderr!r}")
                        row = dict(identity=identity, verdict=verdict, exit=proc.returncode)
                    requests = served.result(timeout=6)
                    require(requests == int(code == 0), f"Unexpected request count for {identity} {label}")
                    observed.append(dict(row, case=label, requests=requests))
    result = {"status": "pass", "backend": ssl.OPENSSL_VERSION, "checks": outcomes}
    if native is not None:
        result["native_checks"] = observed
    return result


def serve_tls(peer, context):
    conn, addr = peer.accept()
    with conn:
        require(addr[0] == LOCAL, "Non-loopback TLS peer")
        conn.settimeout(4)
        try:
            secure = context.wrap_socket(conn, server_side=True)
        except (ssl.SSLError, ConnectionResetError):
            return 0
        with secure:
            request = b"GET /probe HTTP/1.0\r\n\r\n"
            require(read(secure, len(request)) == request, "Unexpected TLS request")
            secure.sendall(b"HTTP/1.0 200 OK\r\n\r\n")
            return 1


def run(client):
    local = subprocess.run([client], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=25)
    require(local.returncode in (0, 3) and not local.stderr, f"Native checks failed: {local.stdout!r}")
    rows = {}
    for line in local.stdout.splitlines():
        case, status, detail = line.split(" ", 2)
        require(case not in rows and status in ("pass", "blocked") and detail, "Invalid native status")
        rows[case] = {"status": status, "observed": detail}
    require(tuple(rows) == CASES, "Incomplete C++ results")
    require((local.returncode == 3) == any(r["status"] == "blocked" for r in rows.values()), "Wrong exit code")
    for case, row in rows.items():
        if case == "N07":
            continue
        try:
            if case == "N09":
                checks = http_controls(client)
                require(checks["valid"] == f"{case} {row['status']} {row['observed']}", "Different N09 result")
                row.update(peer_control="pass", rejected_control=checks["rejected"]["redirect"], checks=checks)
                continue
            good = drive(client, case, False)
            require(good == f"{case} {row['status']} {row['observed']}", f"Different peer result: {good!r}")
            row["rejected_control"] = drive(client, case, True)
            row["peer_control"] = "pass"
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            row.update(peer_control="fail", error=str(error))
    reference = tls_controls(client)
    rows["N07"]["peer_control"] = reference["status"]
    if "native_checks" in reference:
        rows["N07"]["checks"] = reference.pop("native_checks")
    return {"native": rows, "python_tls_reference_only": reference}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        report = run(args.client.resolve(strict=True))
        rows = report["native"].values()
        code = 1 if any(row.get("peer_control") == "fail" for row in rows) else (
            3 if any("blocked" in (row["status"], row.get("peer_control")) for row in rows) else 0)
    except (OSError, ValueError, subprocess.SubprocessError, TimeoutError) as error:
        report, code = {"error": str(error)}, 1
    text = json.dumps(report, indent=2) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as file:
            file.write(text)
    print(text, end="")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
