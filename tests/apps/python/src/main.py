from app import counter, media
import sys
import exewiz_sdk as sdk

if sdk.save_path("tally").name != "slot-tally.txt":
    sys.exit(2)
try:
    sdk.save_path("../escape")
    sys.exit(2)
except ValueError:
    pass

if sys.argv[2] == "http":
    import socket

    with socket.create_connection(("127.0.0.1", int(sys.argv[1])), timeout=3) as sock:
        sock.sendall(b"GET /probe HTTP/1.0\r\n\r\n")
        with sock.makefile("rb") as stream:
            data = stream.read(128)
    header = b"HTTP/1.0 200 OK\r\nContent-Length: 8\r\n\r\n"
    if len(data) != len(header) + 8 or not data.startswith(header):
        sys.exit(2)
    sys.stdout.buffer.write(data[len(header):])
    sys.exit(0)

if sys.argv[2] == "media":
    media.transform()
    sys.exit(0)

try:
    print(counter.next_count(int(sys.argv[1]), sys.argv[2]))
except (OSError, ValueError, KeyError):
    sys.exit(2)
