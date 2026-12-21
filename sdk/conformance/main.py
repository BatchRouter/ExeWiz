import sys
import exewiz_sdk as sdk

if sdk.save_path("tally").name != "slot-tally.txt":
    sys.exit(2)
try:
    sdk.save_path("../escape")
    sys.exit(2)
except ValueError:
    pass

if sys.argv[2] == "media":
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
    sys.exit(0)

count = int(sys.argv[1])
actions = {"add": min(count + 1, 999), "undo": max(count - 1, 0), "reset": 0}
if sys.argv[2] not in actions:
    sys.exit(2)
print(actions[sys.argv[2]])
