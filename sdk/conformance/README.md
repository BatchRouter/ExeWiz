# Tally SDK checks

Each source-only sample controls the same native window. Use **Add**, **Undo** and **Reset**, or press Right, Left and R. Escape closes the window. Opening the sample again restores its count. The window uses one ExeWiz renderer, so the language implementations only need to agree on the behavior.

## Source projects and test folders

Each [language project](../../tests/apps/README.md) includes its build settings, entry point, SDK helper, application modules, nested assets and independent tests. Copy an entire project to work on it separately. The C# build can download dependencies. The Python and JavaScript tests require their runtimes.

With a development launcher and Python 3.11 or newer, run the following command at the ExeWiz root. It creates a new `tests/build` folder. Choose a new destination with `--out` for repeat runs. Existing results stay intact.

```sh
python3 scripts/build_test_apps.py target/debug/ewiz --run
```

Omit `--run` to prepare packages without compiling and executing the examples. Each active language folder contains the Suite and Tally EWZ files, project sources, checksums and a readable summary. Five also contain a separate terminal-only Sum package. A local run adds `test.log` and separate desktop and headless JSON reports. The hosted report records the tested digest. If it differs, the summary identifies the old run as a baseline.

The runner stages only the reviewed files in a private directory. The counter reads `assets/counter/limit.txt` there. The SDK check changes the limit and then removes it to test the error path. ExeWiz rejects changed EWZ files before compilation. This is still a fixed sample loader. It cannot compile an arbitrary project directory.

## Build and run

Use a source checkout of this branch. ExeWiz 0.5.1 cannot open these experimental packages. Build both launchers with the desktop dependencies from the [build guide](../../packaging/README.md).

```sh
cargo build --locked --bins
./target/debug/ewiz lab pack samples
./target/debug/ewiz lab check samples/Tally-rust.ewz
./target/debug/ewiz samples/Tally-rust.ewz -- add
./target/debug/ewiz lab open samples/Tally-rust.ewz
```

Choose a new directory for the pack step. Use the same build of ExeWiz to open the result. For a desktop test, open a generated file with the new ExeWiz launcher and confirm the build. The launcher leaves the default system file handler unchanged until you explicitly enable it.

| File suffix | Sample source | Required tools | Execution |
| --- | --- | --- | --- |
| rust | [main.rs](../../tests/apps/rust/src/main.rs) | Rust compiler and native linker | Native |
| go | [main.go](../../tests/apps/go/main.go) | Go 1.21 or newer | Native, cgo disabled |
| c | [main.c](../../tests/apps/c/src/main.c) | C17 compiler and linker | Native |
| cpp | [main.cpp](../../tests/apps/cpp/src/main.cpp) | C++17 compiler and linker | Native |
| csharp | [Program.cs](../../tests/apps/csharp/src/Program.cs) | .NET 10 SDK and Native AOT prerequisites | Native AOT, first restore can download dependencies |
| java | [Tally.java](../../tests/apps/java/src/Tally.java) | GraalVM Community JDK 25 with Native Image and native build tools | Native AOT |
| js | [main.mjs](../../tests/apps/js/src/main.mjs) | Node.js 22 or newer | Node compatibility |
| python | [main.py](../../tests/apps/python/src/main.py) | Python 3 | Python compatibility |

On Windows, start from the matching Visual Studio Developer Command Prompt for C and C++. On macOS, install the Command Line Tools. The systems above rely on developer tools already on the host. A compiler distribution, offline dependency provisioning and native profiles for the two runtime-based samples remain open work.

## Contract

The lab archives contain a manifest, source and the matching [SDK v1 helper](../../docs/sdk.md). The host checks the entire archive against the built-in reference before reading any member or launching tools. Altered, additional and unrecognized files fail closed. These fixtures cannot install third-party code or define their own build commands. An ordinary project needs a separate review and packaging flow.

The host passes the current count and an event as two arguments. Each implementation validates the save slot through its helper, rejects an invalid slot and returns a decimal count from 0 to 999. Unknown events must return 2 with no standard output. The host writes successful changes through the SDK. It starts a fresh process for each event so this test can inspect exit status and output. A production interactive app would normally keep its process alive.

The terminal accepts one action per call, `add`, `undo` or `reset`. It prints the new count and shares the save slot with the desktop for that language.

The check command exercises increment, decrement, both limits, reset, invalid event handling and an isolated test slot. It leaves the visible tally unchanged. The native window is shared by all eight variants. A matching screenshot tests that renderer and its event handling. It does not show that each language can draw its own native widgets.

## Compare languages and hosts

Run `python3 scripts/check_lab.py target/debug/ewiz` for the whole set or append the desired suffixes. Every generated archive must match [SHA256SUMS](SHA256SUMS). Review a source change before regenerating this file from a new output directory with `sha256sum Tally-*.ewz`. The lab checks the host program's executable format and architecture for all native adapters. The JS and Python tests exercise the runtime compatibility path.

Each binding reads a [2,000-byte fixture](../../src/lab/media.rs), preserves a zero-padded UTF-8 header, premultiplies 256 RGBA pixels and halves 480 signed 16-bit audio samples. The checker compares every output byte and verifies that a truncated input fails without creating an output file. This tests the math and file I/O. Speakers, audio drivers and GPU presentation require separate tests.

On Linux, install Xvfb, xauth, xdotool and Pillow with X11 support. Run `python3 scripts/check_lab_window.py target/debug/ewiz`. It opens its own virtual display, exercises keyboard input and compares screenshots at two counts, after Undo and after Reset. The eight samples produced matching images on Linux x64 on 21 December 2026.

The [native source workflow](../../.github/workflows/native-source.yml) uses temporary native Windows, macOS and Linux runners on x64 and ARM64. Java is excluded on Windows ARM64 and Intel macOS because the selected GraalVM Community release lacks those downloads. A missing profile remains unverified. See [the full test plan](../../research/reports/Testing%20native%20EWZ%20applications.md) for what still needs a device.

## Run the full platform checklist

Build the current development binaries first. Use a new directory and new report filenames. The [83-check catalog](../../research/reports/EWZ%20platform%20qualification.md) drives the filters and expected results. Each suite archive contains its language implementation, SDK helper, the shader and the exact checklist. This lab accepts only byte-identical built-in fixtures. A catalog, shader or source edit requires fresh packages and reviewed [digests](SUITE-SHA256SUMS).

```sh
cargo build --locked --bins
target/debug/ewiz lab pack-suite platform-samples
target/debug/ewiz lab suite platform-samples/Suite-rust.ewz
target/debug/ewiz lab suite platform-samples/Suite-rust.ewz --auto --report window.json
target/debug/ewiz lab suite platform-samples/Suite-rust.ewz --headless --report logic.json
```

Open a Suite file with the development desktop launcher or use the third command above. Choose **Run all tests**. The window shows an OpenGL cube that rounds into a sphere, a working Tally and four PNG layers moving at different speeds. Pause animation between runs, filter by area or search for a requirement. Use **Outstanding only** to keep failures and gaps visible. The test loop runs for at least 6.2 seconds. It saves JSON under the ExeWiz profile's reports directory unless you supply a new path. **Copy report path** copies its location.

The automated window run measures application frame intervals during a mixed workload, including framebuffer readbacks. It records the renderer, frame samples, median, p95 and FPS. Four screenshots stay in memory only long enough to sample motion and contrast. The report retains numerical fingerprints. A changing image alone cannot verify exact geometry, color accuracy, hardware acceleration or latency to a physical display. Compare like-for-like display scale, window size, renderer, refresh and power settings. Do not rank language rendering speed from a shared Rust renderer.

### Test networking in the selected language

N12 starts the selected program twice. Each process connects to an ephemeral IPv4 loopback port and requests `/probe` over TCP. The host checks the request, declares an eight-byte HTTP/1.0 body and sends a fresh hexadecimal value in two writes. The first client must return all eight bytes unchanged. The second receives only seven bytes and must exit with status 2 and empty stdout. The host enforces timeouts and reaps stalled clients. TCP may combine the writes into a single read.

The [host fixture](../../src/lab/suite/network.rs) and [C and C++ helper](../../tests/apps/c/src/http_probe.h) show the byte contract. The other six samples each implement their own client. A pass covers that fixed response, local sockets, stream reads, EOF handling and the process result. DNS, TLS, redirects, proxy settings and external network access have separate requirements. N01–N05 still exercise the host.

Regenerate both Tally and Suite packages after updating the samples. The development launcher accepts only the exact packages it generates. Use an earlier checkout to reproduce an older set of package hashes.

The headless mode leaves the four window tests untested. All networking in this run stays on loopback. Camera, microphone, system settings and external endpoints are outside this button's scope. A successful command means the executed checks passed. The report keeps full qualification false while requirements are outstanding.

Use `python3 scripts/check_suite.py target/debug/ewiz results` to run all eight profiles on a machine with their toolchains. Append profile names to select a subset. Add `--window` on a desktop or isolated graphical test display. The harness verifies report identity, full catalog presence and the exact expected outcome per test. It gives each profile a separate report. See the [driver](../../scripts/check_suite.py) and [host matrix](../../.github/workflows/native-source.yml).
