# Native platform test evidence

At [ExeWiz 814c629](https://github.com/BatchRouter/ExeWiz/tree/814c6296fbf51fe782d01024de81c6e60802dfa7), the suite passed every check it executed. It implemented at most 27 of the [83 catalog entries](../reports/EWZ%20platform%20qualification.md) per run. A passing run establishes only the checks reported for that app, machine and mode.

| Runs | Profiles | Checks passed | What ran |
| --- | ---: | ---: | --- |
| [Headless](https://github.com/BatchRouter/ExeWiz/actions/runs/50830604944) | 46 | 1,046 | Linux, Windows and macOS on x64 and ARM64 |
| [Desktop](https://github.com/BatchRouter/CoreWiz/actions/runs/50830745753) | 24 | 642 | Linux x64 and Windows x64 on Mesa llvmpipe, macOS ARM64 on Apple Software Renderer |
| Local desktop | 8 | 214 | Linux x64 on a private X11 display with Mesa llvmpipe |

The [archived results](814c629.json) contain the package digests, original report hashes, outcomes by catalog ID, timings and frame samples. Counts include repeated checks. The eight programs share a Rust host for the window, shader and network probes. Frame timings include presentation and scheduling. They cannot establish GPU performance or compare language speeds.

C, C++, C#, Go and Rust ran natively on six hosts. Java used GraalVM Native Image on four. Windows ARM64 and Intel macOS lacked that JDK build. Python and JavaScript required runtimes. Native desktop reports each show 27 passes, 42 planned checks, nine device checks and five checks that require permission. Runtime profiles lack the native-output pass. Headless runs leave four window checks untested. All reports keep `qualified` false.

## Reproduce the checks

Use the [suite setup and toolchains](../../sdk/conformance/README.md) and a fresh output directory for each command. On Windows use the path to ewiz.exe. The [ExeWiz workflow](../../.github/workflows/native-source.yml) now requests both modes on all six hosts. It omits Java on two hosts. Its ephemeral Windows jobs verify a pinned [Mesa llvmpipe archive](https://github.com/mmozeiko/build-mesa/releases/tag/26.3.2) for the corresponding CPU. The archive above predates this workflow change. The [desktop workflow](https://github.com/BatchRouter/CoreWiz/blob/f1c61e3231b73dd9d369d2a83409223d93c063cf/.github/workflows/ewz-desktop.yml) pins the tested ExeWiz revision and graphics setup.

```sh
python3 scripts/check_suite.py target/debug/ewiz headless-reports
python3 scripts/check_suite.py target/debug/ewiz desktop-reports --window
```

The [test driver](../../scripts/check_suite.py) checks each generated package against the [eight source digests](../../sdk/conformance/SUITE-SHA256SUMS) and checks each outcome. To reconstruct the archive from original artifacts, put each set of language JSON files under `evidence/headless/HOST` or `evidence/desktop/HOST`. Use host names such as `linux-x64` and `macos-arm64` from the JSON. Put the additional local reports in `evidence/local`, or omit the last option for hosted evidence alone. Run the [collector](../../scripts/collect_suite_reports.py) against the matching catalog and digests.

```sh
python3 scripts/collect_suite_reports.py evidence \
  --commit 814c6296fbf51fe782d01024de81c6e60802dfa7 \
  --headless-run 50830604944 --desktop-run 50830745753 \
  --local-linux evidence/local > collected.json
```

For a combined ExeWiz workflow run, omit `--desktop-run` and supply six host directories for each mode. The collector checks host, language, package and case order. The workflow run IDs and revision come from the person collecting the evidence. Check them against the workflow and checkout logs before publication. Raw diagnostics and screen captures stay outside the archive. New runs produce new timings and hashes.

## Independent Go applications

[PNGInfo](../native/pnginfo/README.md) exercises the separate Go adapter. It checks valid and malformed PNGs, a direct build and an independent expected output. The loop-variable test verifies Go 1.21 semantics even on a newer compiler. In the Linux x64 [offline test](../native/offline-png.sh), Bubblewrap provided a fresh home and cache, a private network namespace and an already installed read-only Go toolchain. The ordinary and isolated programs had the same SHA-256, `597a965fe83288a05e98e976275b8395bbbb48e3c723d086d48373ce21943eb8`. This leaves offline provisioning of Go itself untested.

The [UTF-8 counter](../native/utf8count/main.go) is a second independent Linux x64 example. The 608-byte archive produced the expected result for three Unicode code points and returned status 2 for an invalid byte. The [extended Go check](../../scripts/check_source_go.py) also rejects oversized input and a Go 1.22 integer range under the 1.21 profile. It changes a five-byte label without changing the source size or timestamp and requires fresh output. These follow-up checks ran locally after the archived suite. They exercise recompilation with a fresh project directory. ExeWiz does not yet have a persistent build cache for this profile. Review the source before building and use new output paths.

```sh
target/debug/ewiz lab pack-go research/native/utf8count/main.go Count.ewz
target/debug/ewiz lab compile-go Count.ewz --sha256 cb4309c5f90dc8d3ab26e43a78cd43fc6a3fb3a02dfab440da37744ad25530cf Count
printf 'Å雪🧭' | ./Count
# 9 bytes, 3 code points
printf '\377' | ./Count
# invalid input on stderr, exit 2
```
