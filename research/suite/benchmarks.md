# Three command-line workloads on Linux

Snapshot of [CoreWiz b9b13f2](https://github.com/BatchRouter/CoreWiz/blob/b9b13f230340112d6d13930b71ea4bb2deb8dd27/research/cli/README.md) on 21 December 2026. Links point to local copies where available. Run commands from CoreWiz.

On 21 December 2026 GrepWiz had the lowest median for a literal search of one warm 64 MiB text file. GNU sha256sum completed the SHA-256 workload in about half the time HashWiz took. GNU cp had a lower median than CopyWiz, while CopyWiz had the lower p95. These results cover this workload on one machine.

| Workload | Tool | Median ms | p95 ms | Peak RSS KiB |
| --- | --- | ---: | ---: | ---: |
| 128 matching lines | GrepWiz 0.2.0 | 15.186 | 23.536 | 5,912 |
| 128 matching lines | ripgrep 15.2.0 | 17.302 | 23.967 | 69,984 |
| SHA-256 | HashWiz 0.2.0 | 329.094 | 372.916 | 4,876 |
| SHA-256 | GNU sha256sum 9.4 | 165.839 | 188.127 | 3,336 |
| Single file copy | CopyWiz 0.5.0 | 30.929 | 39.029 | 2,692 |
| Single file copy | GNU cp 9.4 | 28.517 | 52.278 | 2,232 |

## Reproduce the comparison

Run `python3 research/cli/compare.py > run.json` on Linux with GNU time at `/usr/bin/time`, the versions above on PATH and a readable CPU governor. Compare the input digest, command arguments and raw times with [the reference run](cli-linux-x64.json). The [driver](compare.py) generates 524,288 fixed-length lines and checks every match and checksum. It reads each destination back and compares its digest outside the timed interval. No measured invocation failed or returned a different answer.

The host ran Linux Mint 22.3 on x86-64 with the powersave governor. Two warmups per command preceded 30 measured runs in alternating order. Wall time includes process startup, the GNU time wrapper and output capture. RSS includes file-backed mappings. The two copy commands disable cloning and omit timestamp preservation. Neither run measures durable writes after a power loss. The source fits in the page cache. This is a busy workstation with no clock or CPU pinning. Small differences need repetition on another host before publication as a product claim.

Next, profile HashWiz's SHA-256 path on the same input. Keep BLAKE3 results separate. Compare many small files and large streaming reads separately. Measure copies to independent devices with and without verification. For search, add regex, binary input, no-match queries and cold directory traversal.
