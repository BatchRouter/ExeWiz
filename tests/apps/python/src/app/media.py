import sys


def transform():
    from pathlib import Path
    from struct import pack_into, unpack_from

    data = bytearray(Path("input.bin").read_bytes())
    if len(data) != 2000:
        sys.exit(2)
    for i in range(16, 1040, 4):
        for j in range(i, i + 3):
            data[j] = (data[j] * data[i + 3] + 127) // 255
    for i in range(1040, len(data), 2):
        sample, = unpack_from("<h", data, i)
        pack_into("<h", data, i, int(sample * 0.5))
    Path("output.bin").write_bytes(data)
