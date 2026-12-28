"""Drive the compiled C++ network test client against an independent IPv4 peer."""

import argparse
import errno
from pathlib import Path
import secrets
import socket
import subprocess
import time

REQUEST = b"GET /probe HTTP/1.0\r\n\r\n"
HEADER = b"HTTP/1.0 200 OK\r\nContent-Length: 8\r\n\r\n"


def probe(client, case, response, expected):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(5)
        argv = [client, "--probe", str(listener.getsockname()[1])]
        with subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE) as process:
            try:
                connection, peer = listener.accept()
                with connection:
                    if peer[0] != "127.0.0.1":
                        raise RuntimeError(f"{case}: unexpected peer")
                    connection.settimeout(5)
                    received = b""
                    while len(received) < len(REQUEST):
                        part = connection.recv(3)
                        if not part:
                            break
                        received += part
                    if received != REQUEST:
                        raise RuntimeError(f"{case}: wrong HTTP request {received!r}")
                    begin = time.monotonic()
                    if response is not None:
                        for part in response:
                            connection.sendall(part)
                            time.sleep(0.008)
                        try:
                            connection.shutdown(socket.SHUT_WR)
                        except OSError as error:
                            # A rejected header can close the socket with the body still queued.
                            if expected or error.errno not in (errno.ENOTCONN, errno.ECONNRESET, errno.EPIPE):
                                raise
                    stdout, stderr = process.communicate(timeout=5)
                    elapsed = time.monotonic() - begin
                    if response is None and not 1.5 <= elapsed <= 5:
                        raise RuntimeError(f"Idle deadline outside tolerance: {elapsed:.3f}s")
                    try:
                        if connection.recv(1):
                            raise RuntimeError(f"{case}: trailing request bytes")
                    except ConnectionResetError:
                        if expected:
                            raise
                if (process.returncode, stdout, stderr) != (0 if expected else 2, expected, b""):
                    raise RuntimeError(f"{case}: exit {process.returncode}, stdout={stdout!r}, stderr={stderr!r}")
                print(f"{case} pass, request={received!r}, response={stdout!r}, elapsed={elapsed:.3f}s")
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", type=Path, help="path to the compiled network_test executable")
    client = parser.parse_args().client.resolve(strict=True)
    token = secrets.token_hex(4).encode("ascii")
    probe(client, "split", [HEADER[:7], HEADER[7:], token[:3], token[3:]], token)
    probe(client, "short", [HEADER, token[:-1]], b"")
    probe(client, "overlong", [HEADER + token + b"!"], b"")
    probe(client, "wrong status", [HEADER.replace(b"200", b"404") + token], b"")
    probe(client, "wrong length", [HEADER.replace(b": 8", b": 7") + token], b"")
    probe(client, "closed early", [HEADER[:-1]], b"")
    probe(client, "idle", None, b"")


if __name__ == "__main__":
    main()
